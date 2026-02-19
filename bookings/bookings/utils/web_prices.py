from contextlib import suppress
from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING, Literal

import frappe
from webshop.webshop.doctype.webshop_settings.webshop_settings import get_shopping_cart_settings

if TYPE_CHECKING:
	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource
	from bookings.bookings.doctype.booking_resource_pricing.booking_resource_pricing import (
		BookingResourcePricing,
	)
	from bookings.bookings.doctype.booking_settings.booking_settings import BookingSettings


class BookingsUnsupportedUOM(frappe.ValidationError):
	pass


@dataclass
class uom_conversion_factor_t:
	from_uom: str
	to_uom: str
	value: float


@dataclass
class price_details_t:
	from_uom: str
	to_uom: str
	target_type: Literal["Minute", "Day", "Week", "Month", "Year"]
	conversion_factor: float = 1.0
	selector: Literal["short", "long", None] = None
	price_doc: "BookingResourcePricing | None" = None
	formatted_rate: "str | None" = None

	@property
	def uom(self):
		return self.from_uom

	@property
	def rate(self):
		if self.price_doc:
			return self.price_doc.rate
		raise AttributeError("rate (not available without price_doc)")


def get_website_prices(booking_resource: "BookingResource"):
	price_mapping = {x.from_uom: x for x in get_uom_details(booking_resource)}
	cart_settings = get_shopping_cart_settings()
	customer = _resolve_customer()
	selling_price_list = get_price_list(cart_settings, customer)

	seen_uoms = set()
	for price in booking_resource.prices:
		if price.price_list and price.price_list != selling_price_list:
			continue
		if price.uom in seen_uoms:
			continue
		price_list_rate = get_resource_price(booking_resource, cart_settings, price.uom, customer=customer)
		if not price_list_rate or price.uom != price_list_rate.uom:
			continue
		price.rate = price_list_rate.get("price_list_rate") or price.rate
		if details := price_mapping.get(price.uom):
			details.formatted_rate = price_list_rate.get("formatted_price")
			details.price_doc = price.as_dict(
				no_default_fields=True,
				no_child_table_fields=True,
			)  # type: ignore
			seen_uoms.add(price.uom)
			yield details


def validate_uoms(booking_resource: "BookingResource"):
	# Explicitly consume the iterator to raise an exception if there are any unsupported UOMs
	source_uoms = {price.uom for price in booking_resource.prices}
	seen_uoms = {x.from_uom for x in get_uom_details(booking_resource)}

	unsupported_uoms = source_uoms - seen_uoms
	if unsupported_uoms:
		raise BookingsUnsupportedUOM(f"Unsupported UOMs: {unsupported_uoms}")


def get_uom_details(booking_resource: "BookingResource"):
	booking_settings: "BookingSettings" = frappe.get_cached_doc("Booking Settings")  # type: ignore
	uom_infos = booking_settings.get_uom_infos()

	source_uoms = {price.uom for price in booking_resource.prices}
	target_uoms = set(uom_infos.keys())

	implicit_conversion_factors = [
		uom_conversion_factor_t(
			from_uom=info.from_uom,
			to_uom=info.to_uom,
			value=info.value or 1.0,
		)
		for info in uom_infos.values()
	]
	explicit_conversion_factors: list[uom_conversion_factor_t] = frappe.get_all(
		"UOM Conversion Factor",
		filters={
			"from_uom": ("in", source_uoms),
			"to_uom": ("in", target_uoms),
		},
		fields=["from_uom", "to_uom", "value"],
		order_by="modified desc",
	)

	all_conversion_factors = chain(explicit_conversion_factors, implicit_conversion_factors)

	seen_source_uoms = set()
	for factor in all_conversion_factors:
		src_uom, tgt_uom = factor.from_uom, factor.to_uom

		# The price is not specified in the resource
		if src_uom not in source_uoms:
			continue  # NEVER raise an exception here

		# The price can't be handled by the booking system (not in Booking Settings)
		if tgt_uom not in target_uoms:
			continue  # NEVER raise an exception here

		# There is a duplicate conversion factor
		if src_uom in seen_source_uoms:
			continue
		seen_source_uoms.add(src_uom)

		yield price_details_t(
			from_uom=src_uom,
			to_uom=tgt_uom,
			target_type=uom_infos[tgt_uom].target_type,
			selector=uom_infos[tgt_uom].selector,
			conversion_factor=factor.value,
		)


def get_conversion_factor(from_uom, to_uom):
	return frappe.db.get_value(
		"UOM Conversion Factor",
		{"from_uom": from_uom, "to_uom": to_uom},
		"value",
	)


def get_resource_price(resource, cart_settings, uom=None, customer=None):
	from erpnext.utilities.product import get_price

	if customer is None:
		customer = _resolve_customer()

	customer_group = customer.get("customer_group") if customer else cart_settings.default_customer_group

	return get_price(
		resource.item,
		get_price_list(cart_settings, customer),
		customer_group,
		cart_settings.company,
		uom=uom,
		party=customer,
	)


def _resolve_customer():
	"""Resolve the current session's customer record, or None for guests."""
	if frappe.session.user == "Guest":
		return None
	from webshop.webshop.shopping_cart.cart import get_party

	with suppress(frappe.Redirect):
		return get_party()
	return None


def get_price_list(cart_settings, customer=None):
	from erpnext.accounts.party import get_default_price_list

	selling_price_list = None

	# check if default customer price list exists
	if customer:
		selling_price_list = get_default_price_list(customer)

	# check default price list in shopping cart
	if not selling_price_list:
		selling_price_list = cart_settings.price_list

	return selling_price_list
