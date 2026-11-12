# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

from collections import defaultdict
from dataclasses import dataclass

import frappe
from frappe.query_builder.functions import IfNull
from frappe.types import DF
from frappe.utils import flt

FILTER_MAP = {
	"Item Price": {
		"item": "item_code",
		"rate": "price_list_rate",
		"uom": "uom",
		"price_list": "price_list",
	},
}

FIELD_MAP = {
	"Item Price": {
		"item_price": "name",
	},
}

LINKED_DOCTYPES = sorted(FILTER_MAP.keys())


def remap_get_fields(doctype: str) -> set[str]:
	res = set()
	for f in FILTER_MAP.get(doctype, {}).values():
		res.add(f)
	for f in FIELD_MAP.get(doctype, {}).values():
		res.add(f)
	return res


def remap_filters(doctype: str, filters: list[tuple[str, str, str, str]]) -> list[tuple[str, str, str, str]]:
	"""
	Remap filters to the correct doctype
	"""
	out = []
	mapp = FILTER_MAP.get(doctype, {})
	for f in filters:
		fn = mapp.get(f[1], f[1])
		if fn and frappe.get_meta(doctype).get_field(fn):
			out.append((doctype, fn, f[2], f[3]))
	return out


def remap_fields(doctype: str, doc: dict):
	"""
	Remap fields to the correct doctype
	"""
	out = frappe._dict()
	mapp = {
		**FILTER_MAP.get(doctype, {}),
		**FIELD_MAP.get(doctype, {}),
	}
	mapp = {v: k for k, v in mapp.items()}
	for k, v in doc.items():
		if k in mapp:
			out[mapp[k]] = v
		else:
			out[k] = v
	return out


def get_default_price_list() -> str | None:
	price_list: str | None = None
	if price_list := frappe.db.get_single_value("Booking Settings", "cart_price_list"):
		return price_list
	if price_list := frappe.db.get_single_value("Selling Settings", "selling_price_list"):
		return price_list
	if price_list := frappe.db.get_default("selling_price_list"):
		return price_list
	if price_list := frappe.db.get_value("Price List", {"selling": 1}, "name"):
		return price_list
	frappe.throw("Please define a Price List in the Booking Settings shopping cart configuration")
	# return None


def get_item_price_details(
	item_code: str,
	customer: str | None = None,
	company: str | None = None,
	price_list: str | None = None,
	qty: float = 1,
) -> frappe._dict | None:
	"""Resolve the selling price-list rate and currency for an Item.

	Pure and session-independent: the caller passes the customer/company explicitly so the
	same lookup can be used both from the portal (session party) and from server-side
	invoicing (the registration's own customer), guaranteeing the displayed price and the
	charged price match. Returns ``None`` on any lookup failure so callers can fall back.

	``qty`` must be > 0: ERPNext's ``get_price_list_rate_for`` discards the resolved Item Price
	when no quantity is supplied. The returned ``rate`` is per-unit regardless of ``qty``.
	"""
	from erpnext.accounts.party import get_default_price_list as get_party_default_price_list
	from erpnext.stock.get_item_details import (
		get_item_details,
		get_price_list_currency_and_exchange_rate,
	)

	from bookings.bookings.shopping_cart.settings import get_shopping_cart_settings

	try:
		if not price_list:
			if customer:
				party = frappe.get_cached_doc("Customer", customer)
				price_list = get_party_default_price_list(party)
			if not price_list:
				price_list = get_shopping_cart_settings().price_list

		args = frappe._dict(
			{
				"company": company,
				"customer": customer,
				"item_code": item_code,
				"price_list": price_list,
				"selling_price_list": price_list,
				"qty": qty or 1,
				"doctype": "Quotation",
			}
		)
		pl_details = get_price_list_currency_and_exchange_rate(args)  # order matters
		args.currency = pl_details.price_list_currency
		it_details = get_item_details(args)
		it_details.update(pl_details)

		return frappe._dict(
			item_code=item_code,
			rate=it_details.price_list_rate,
			currency=it_details.price_list_currency,
		)
	except Exception:
		frappe.log_error(
			title="Failed to resolve Item price details",
			reference_doctype="Item",
			reference_name=item_code,
		)
		return None


@dataclass(frozen=True)
class RegistrationPrice:
	"""Per-unit price of an event registration.

	The price is the selling rate of the billing Item, as the cart prices it. When there is no
	Item, or the Item has no price, it falls back to the flat amount of the event.
	The registration (invoice) and the public pages (event card, portal) use this class,
	so the price shown is the price charged.
	"""

	item_code: str | None = None
	item_details: frappe._dict | None = None
	flat_amount: float = 0
	company: str | None = None

	@classmethod
	def for_event(
		cls,
		event_item_code: str | None,
		flat_amount: float | None = 0,
		customer: str | None = None,
		company: str | None = None,
	) -> "RegistrationPrice":
		"""Resolve the price of a registration to an event, without a registration document."""
		from bookings.bookings.shopping_cart.settings import get_shopping_cart_settings

		item_code = get_registration_item_code(event_item_code)
		company = company or get_shopping_cart_settings().company
		item_details = (
			get_item_price_details(item_code, customer=customer, company=company) if item_code else None
		)
		return cls(item_code, item_details, flt(flat_amount), company)

	@property
	def from_item(self) -> bool:
		return bool(self.item_details and self.item_details.rate)

	@property
	def rate(self) -> float:
		return flt(self.item_details.rate) if self.from_item else flt(self.flat_amount)

	@property
	def currency(self) -> str | None:
		"""Price-list currency of the Item, else the default currency of the company."""
		if self.from_item and self.item_details.currency:
			return self.item_details.currency
		if self.company:
			return frappe.get_cached_value("Company", self.company, "default_currency")
		return None

	@property
	def is_free(self) -> bool:
		return self.rate <= 0

	def as_dict(self) -> frappe._dict:
		return frappe._dict(item_code=self.item_code, rate=self.rate, currency=self.currency)


def get_registration_item_code(event_item_code: str | None) -> str | None:
	"""The Item that bills a registration: the Item of the event, else the Booking Settings default."""
	item_code = event_item_code or frappe.get_cached_value(
		"Booking Settings", "Booking Settings", "registration_item_code"
	)
	return str(item_code) if item_code else None


def get_defaults(item: str):
	return {
		"customer": None,
		"item_code": item,
		"price_list": get_default_price_list(),
		"buying": False,
		"selling": True,
	}


@dataclass
class BookingResourcePricingHandler(frappe._dict):
	item_price: DF.Link | None
	item: DF.Link
	rate: DF.Currency
	uom: DF.Link
	price_list: DF.Link
	name: str | None = None
	doctype: str | None = None
	parent: str | None = None
	parenttype: str | None = None
	parentfield: str | None = None
	idx: int | None = None

	def db_set(self, *args, **kwargs):
		return None

	@staticmethod
	def create_or_update_item_price(doc: "BookingResourcePricingHandler", ignore_permissions=False):
		# Get Item Price
		dflts = get_defaults(doc.item)
		if item_price_name := frappe.db.get_value(
			"Item Price",
			{**dflts, "item_code": doc.item, "uom": doc.uom, "price_list": doc.price_list},
			"name",
		):
			item_price_doc = frappe.get_doc("Item Price", item_price_name)
		else:
			item_price_doc = frappe.new_doc("Item Price")
			item_price_doc.update(dflts)

		for brp_field, ip_field in FILTER_MAP["Item Price"].items():
			value = doc.get(brp_field)
			item_price_doc.set(ip_field, value)

		item_price_doc.save(ignore_permissions=ignore_permissions)
		doc.item_price = item_price_doc.name

	@staticmethod
	def delete_item_price(doc: "BookingResourcePricingHandler", ignore_permissions=False):
		# Drop the item price
		if doc.get("item_price"):
			doc.db_set("item_price", None)
			frappe.delete_doc(
				"Item Price", doc.item_price, ignore_missing=True, ignore_permissions=ignore_permissions
			)
		else:
			frappe.delete_doc(
				"Item Price",
				get_defaults(doc.item),
				ignore_missing=True,
				ignore_permissions=ignore_permissions,
			)

	@staticmethod
	def list_item_prices(base_filters, ignore_permissions=False) -> list["BookingResourcePricingHandler"]:
		docs_for_doctype = {}

		for dt in LINKED_DOCTYPES:
			DT = frappe.qb.DocType(dt)
			filters = remap_filters(dt, base_filters)
			filters += [
				[dt, "valid_from", "<=", frappe.utils.getdate()],
				[dt, IfNull(DT.valid_upto, "9999-12-31"), ">=", frappe.utils.getdate()],
				[dt, "price_list", "=", get_default_price_list()],
			]
			fields = remap_get_fields(dt)
			docs = frappe.get_all(dt, fields=fields, filters=filters, ignore_permissions=ignore_permissions)
			docs: list[BookingResourcePricingHandler] = [remap_fields(dt, doc) for doc in docs]
			docs_for_doctype[dt] = docs

		# Merge docs by grouping by (item, uom)
		merged = defaultdict(frappe._dict)  # (item, uom) -> [doc]
		for _dt, docs in docs_for_doctype.items():
			for doc in docs:
				key = (flt(doc.rate), frappe.cstr(doc.item), frappe.cstr(doc.uom))
				merged[key].update(doc)

		parent: str | None = None
		parenttype: str | None = None
		parentfield: str | None = None

		for f in base_filters:
			if f[1] == "parent":
				parent = f[3]
			elif f[1] == "parenttype":
				parenttype = f[3]
			elif f[1] == "parentfield":
				parentfield = f[3]

		def _iterate():
			idx = 1
			for key, doc in sorted(merged.items()):
				yield BookingResourcePricingHandler(
					**{
						"doctype": "Booking Resource Pricing",
						"name": f"{'.'.join(map(str, key))}.{idx}",
						"idx": idx,
						"parent": parent,
						"parenttype": parenttype,
						"parentfield": parentfield,
						**doc,
					}
				)
				idx += 1

		return list(_iterate())
