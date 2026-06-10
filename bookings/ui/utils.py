import re
from collections.abc import Iterable
from datetime import datetime
from operator import itemgetter
from typing import TYPE_CHECKING

import frappe
from frappe.utils.caching import request_cache
from frappe.utils.data import convert_utc_to_system_timezone, get_datetime, get_system_timezone
from pytz import timezone

from bookings.bookings.shopping_cart.cart import _get_cart_quotation, get_party
from bookings.bookings.shopping_cart.settings import (
	get_shopping_cart_settings as _get_shopping_cart_settings,
)
from bookings.ui.types import item_info_t, option_t

if TYPE_CHECKING:
	from erpnext.selling.doctype.customer.customer import Customer
	from frappe.desk.doctype.event.event import Event
	from frappe.model.document import Document


def ui_get_party() -> "Customer | None":
	if frappe.session.user == "Guest":
		return None

	# selected_customer_name = customer or frappe.get_request_header("X-Webshop-Customer", "")

	# if selected_customer_name:
	# 	has_portal_access = frappe.db.exists(
	# 		"Portal User",
	# 		{
	# 			"parent": selected_customer_name,
	# 			"parenttype": "Customer",
	# 			"user": frappe.session.user,
	# 		},
	# 	)
	# 	if has_portal_access:
	# 		return frappe.get_cached_doc("Customer", selected_customer_name)  # type: ignore

	try:
		return get_party()  # type: ignore
	except frappe.Redirect:
		frappe.local.flags.redirect_location = ""
		frappe.throw("Shopping cart is not enabled in the Booking Settings")
	except Exception:
		frappe.log_error()
		raise


def ui_get_company():
	return _get_shopping_cart_settings().company


def ui_get_cart():
	party = ui_get_party()
	if not party:
		return None

	cart = _get_cart_quotation(party=party)
	for item in cart.get("items", []):
		item.uom = frappe._(item.uom or "")
	return cart


def is_timezoned(s: str) -> bool:
	# Strings that end with Z or a timezone offset like +HH, +HHMM, +HH:MM, -HH, -HHMM, -HH:MM
	if not s:
		return False
	return bool(re.search(r"(?:Z|[+-]\d{2}(?::?\d{2})?)$", s))


def normalize_utc_to_system(s: datetime | str | None) -> datetime | None:
	if not s:
		return None
	if isinstance(s, datetime):
		s = s.isoformat()
	if is_timezoned(s):
		d = get_datetime(s)
		assert d
		d = d.astimezone(timezone("UTC"))
		d = convert_utc_to_system_timezone(d)
		d = d.replace(tzinfo=None)
		return d
	return get_datetime(s)


def convert_system_time_to_utc(dt: datetime):
	if not dt.tzinfo:
		tzinfo = timezone(get_system_timezone())
		dt = tzinfo.localize(dt)
	return dt.astimezone(timezone("UTC"))


def ui_translate_options(options: list[option_t], context: str | None = None) -> list[option_t]:
	return sorted(
		(
			{
				"label": frappe._(opt["label"], context=context),
				"value": opt["value"],
			}
			for opt in options
		),
		key=itemgetter("label"),
	)


def ui_get_event(id: str) -> "Event":
	doc: "Event" = frappe.get_cached_doc("Event", id)  # type: ignore
	if not doc.is_website_published():
		doc.check_permission("write")
	else:
		doc.has_website_permission("read", frappe.session.user)
	return doc


def pick(d: "dict | Document", ks: Iterable[str]):
	return {k: d.get(k) for k in ks}


# def ui_get_items_info(item_codes: set[str]) -> dict[str, item_info_t]:
# 	from pypika import functions as fn

# 	# Define the table
# 	IP = frappe.qb.DocType("Item Price")

# 	# Define the filters
# 	filters = (
# 		(IP.item_code.isin(item_codes))
# 		& (IP.price_list.isin(["Vente Standard"]))
# 		& (IP.selling.eq(True))
# 		& (IP.company.eq(ui_get_company()))
# 		& (IP.customer.isin(["", ui_get_party().name]))
# 		& (fn.Coalesce(IP.valid_from, "1900-01-01") < getdate())
# 		& (fn.Coalesce(IP.valid_upto, "9999-01-01") >= getdate())
# 	)

# 	# Define the fields
# 	fields = [
# 		IP.item_code,
# 		fn.Min(IP.price_list_rate).as_("minimum_price"),
# 		fn.Max(IP.price_list_rate).as_("maximum_price"),
# 	]

# 	# Build the query
# 	query = frappe.qb.select(*fields).from_(IP).where(filters).groupby(IP.item_code)
# 	res: list[dict] = query.run(as_dict=True)

# 	return {r["item_code"]: r for r in res}  # type: ignore


def ui_get_item_details(item_code: str, company: str | None = None, price_list: str | None = None):
	from erpnext.stock.get_item_details import get_item_details, get_price_list_currency_and_exchange_rate

	if not company:
		company = ui_get_company()

	if not (party := ui_get_party()):
		return None

	if not price_list:
		price_list = str(_get_shopping_cart_settings().price_list)  # type: ignore

	args = frappe._dict(
		{
			"company": company,
			"customer": party.name,
			"item_code": item_code,
			"price_list": price_list,
			"selling_price_list": price_list,
			"doctype": "Quotation",
		}
	)

	pl_details = get_price_list_currency_and_exchange_rate(args)  # order matters
	args.currency = pl_details.price_list_currency

	it_details = get_item_details(args)
	it_details.update(pl_details)

	return {
		"item_code": item_code,
		"rate": it_details.price_list_rate,
		"currency": it_details.price_list_currency,
	}


@request_cache
def ui_get_settings():
	return frappe.get_cached_doc("Booking Settings")


def get_print_url(doctype: str, doc: dict):
	"""Requires standard permission: frappe.www.printview.validate_print_permission"""
	from urllib.parse import urlencode

	format = doc.get("print_format") or frappe.get_meta(doctype).get("default_print_format")
	lang = frappe.local.lang
	params = {
		"doctype": doctype,
		"name": doc.get("name"),
		"format": format,
		"lang": lang,
	}
	return f"/api/method/frappe.utils.print_format.download_pdf?{urlencode(params)}"
