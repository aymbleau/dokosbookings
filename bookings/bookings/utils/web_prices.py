from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

import frappe

if TYPE_CHECKING:
	from erpnext.venue.doctype.venue_settings.venue_settings import VenueSettings

	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource
	from bookings.bookings.doctype.booking_resource_pricing.booking_resource_pricing import (
		BookingResourcePricing,
	)


class BookingsUnsupportedUOM(frappe.ValidationError):
	pass


@dataclass
class base_uom_t:
	uom: str
	type: str
	is_long: bool


@dataclass
class uom_conversion_factor_t:
	from_uom: str
	to_uom: str
	value: float


@dataclass
class price_details_t:
	from_uom: str
	to_uom: str
	type: str
	is_long: bool
	conversion_factor: float
	price_doc: "BookingResourcePricing | None" = None

	@property
	def uom(self):
		return self.from_uom

	@property
	def rate(self):
		if self.price_doc:
			return self.price_doc.rate
		raise AttributeError("rate (not available without price_doc)")


def price_filter(booking_resource: "BookingResource", price: "BookingResourcePricing"):
	return True


def get_website_prices(booking_resource: "BookingResource"):
	price_mapping = {x.from_uom: x for x in get_uom_details(booking_resource)}
	for price in booking_resource.prices:
		if price_filter(booking_resource, price):
			if details := price_mapping.get(price.uom):
				details.price_doc = price
				yield details


def validate_uoms(booking_resource: "BookingResource"):
	# Explicitly consume the iterator to raise an exception if there are any unsupported UOMs
	source_uoms = {price.uom for price in booking_resource.prices}
	seen_uoms = {x.from_uom for x in get_uom_details(booking_resource)}

	unsupported_uoms = source_uoms - seen_uoms
	if unsupported_uoms:
		raise BookingsUnsupportedUOM(f"Unsupported UOMs: {unsupported_uoms}")


def get_uom_details(booking_resource: "BookingResource"):
	base_uom_mapping = get_base_uom_mapping()

	source_uoms = {price.uom for price in booking_resource.prices}
	target_uoms = set(base_uom_mapping.keys())

	implicit_conversion_factors = get_base_conversion_factors(base_uom_mapping)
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

		# The price can't be handled by the booking system (not in Venue Settings)
		if tgt_uom not in target_uoms:
			continue  # NEVER raise an exception here

		# There is a duplicate conversion factor
		if src_uom in seen_source_uoms:
			continue
		seen_source_uoms.add(src_uom)

		yield price_details_t(
			from_uom=src_uom,
			to_uom=tgt_uom,
			type=base_uom_mapping[tgt_uom].type,
			is_long=base_uom_mapping[tgt_uom].is_long,
			conversion_factor=factor.value,
		)


def get_conversion_factor(from_uom, to_uom):
	return frappe.db.get_value(
		"UOM Conversion Factor",
		{"from_uom": from_uom, "to_uom": to_uom},
		"value",
	)


def get_base_uom_mapping():
	return {uom.uom: uom for uom in get_base_uoms()}


def get_base_uoms():
	venue_settings: "VenueSettings" = frappe.get_cached_doc("Venue Settings")  # type: ignore

	if venue_settings.minute_uom:
		yield base_uom_t(venue_settings.minute_uom, "Minute", False)
	if venue_settings.day_uom:
		yield base_uom_t(venue_settings.day_uom, "Day", True)
	if venue_settings.week_uom:
		yield base_uom_t(venue_settings.week_uom, "Week", True)
	if venue_settings.month_uom:
		yield base_uom_t(venue_settings.month_uom, "Month", True)


def get_base_conversion_factors(base_uom_mapping: dict[str, base_uom_t] | list[str]):
	for uom in base_uom_mapping:
		yield uom_conversion_factor_t(
			from_uom=uom,
			to_uom=uom,
			value=1,
		)
