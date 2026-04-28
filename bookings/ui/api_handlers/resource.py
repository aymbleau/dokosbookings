from collections import defaultdict
from datetime import timedelta
from typing import TYPE_CHECKING

import frappe
import frappe.permissions
from frappe.utils.data import get_weekdays, getdate, nowdate
from webshop.webshop.doctype.webshop_settings.webshop_settings import get_shopping_cart_settings
from webshop.webshop.product_data_engine.query import ProductQuery

from bookings.bookings.utils.web_prices import get_resource_price
from bookings.ui.api_handlers.book import custform_get_custom_fields

if TYPE_CHECKING:
	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource


@frappe.whitelist(allow_guest=True)
def list_resources(limit=0):
	return [x for x in _get_resources(limit=limit)["items"] if x.get("resource")]


@frappe.whitelist(allow_guest=True)
def get_resource(route: str):
	resource = _get_resource_by_route(route)
	can_write = resource.has_permission("write")
	if not can_write and not resource.published:
		raise frappe.DoesNotExistError

	perms = None
	if can_write:
		perms = {"write": True}

	website_item_data = frappe.db.get_value(
		"Website Item",
		resource.website_item,
		["name", "route", "website_image", "web_item_name", "description", "web_long_description"],
		as_dict=True,
	)

	venue = None
	if v := resource.get("venue"):
		venue = {
			"id": v,
			"name": v,
			"label": frappe.get_cached_value("Booking Venue", v, "label"),
		}

	from bookings.bookings.doctype.booking_badge.booking_badge import get_badge_grant_routes

	badges = []
	if resource_badges := [b.badge_type for b in resource.badges]:
		for badge in frappe.get_all(
			"Booking Badge Type", filters={"name": ("in", resource_badges)}, fields=["name", "badge_image"]
		):
			badge.image = frappe.utils.get_url(badge.badge_image) if badge.badge_image else None
			badge.grant_routes = get_badge_grant_routes(badge.name)
			badges.append(badge)

	slideshow_images = _get_slideshow_images(resource.slideshow)

	return {
		"doctype": "Booking Resource",
		"name": resource.name,
		"label": resource.label,
		"item_code": resource.item,
		"item_group": resource.item_group,
		"route": resource.route,
		"html_description": resource.html_description,
		"website_item": resource.website_item,
		"website_item_data": website_item_data,
		"slideshow_images": slideshow_images,
		"can_write": can_write,
		"services": resource.render_services(),
		"prices": sorted(
			[{**x.__dict__, "from_uom_label": frappe._(x.from_uom)} for x in resource.get_website_prices()],
			key=lambda p: (p.get("price_doc") or {}).get("rate") or 0,
		),
		"contracts": resource.grab_contract_types(),
		"schedule": get_schedule(route),
		"venue": venue,
		"calendar_display": resource.calendar_display,
		"custom_fields": custform_get_custom_fields(resource),
		"badges": badges,
		"_perms": perms,
	}


@frappe.whitelist(allow_guest=True)
def get_schedule(route: str):
	resource = _get_resource_by_route(route)
	if not resource.published:
		return []

	cals: set[str | None] = set()
	cals.union(p.availability for p in resource.prices)
	cals.difference_update({"", None})

	schedules: list[tuple[str, str, str]] = frappe.get_all(
		"Booking Availability Slot",
		filters={"parent": ("in", cals)},
		fields=["day", "start_time", "end_time"],
		as_list=True,
	)

	mapp = defaultdict(set)
	for day, start_time, end_time in schedules:
		mapp[day].add(str(start_time).zfill(8)[:5] + "-" + str(end_time).zfill(8)[:5])

	return [
		(
			frappe._(day),
			", ".join(sorted(mapp[day])),
		)
		for day in get_weekdays()
		if mapp[day]
	]
	# mapp = defaultdict(set)
	# for day, start_time, end_time in schedules:
	# 	mapp[day].add(str(start_time).zfill(8))
	# 	mapp[day].add(str(end_time).zfill(8))
	# out: list[tuple[str, str, str]] = []
	# for day in get_weekdays():
	# 	if m := mapp[day]:
	# 		out.append((day, min(m), max(m)))
	# return out


def _get_resource_by_route(route: str):
	name = ""
	name = name or frappe.db.get_value("Booking Resource", {"route": route})
	if not name:
		wi = frappe.db.get_value("Website Item", {"route": route})
		if wi:
			name = frappe.db.get_value("Booking Resource", {"website_item": wi})
	if not name:
		name = route
	try:
		resource: "BookingResource" = frappe.get_cached_doc("Booking Resource", name)  # type: ignore
		return resource
	except Exception:
		raise frappe.DoesNotExistError


def _get_resources(filters=None, limit=0):
	# from webshop.templates.pages.book_resources import get_items
	filters = frappe.parse_json(filters) if filters else {}

	item_codes = frappe.get_all(
		"Booking Resource", {"disabled": 0, "published": 1, "item": ("is", "set")}, pluck="item"
	)

	query_filters = [
		["item_code", "in", item_codes],
		["published", "=", 1],
	]
	if filters.get("item_groups"):
		query_filters.append(["item_group", "in", filters.get("item_groups")])

	search_term = filters.get("search", "")

	# Perform query to get items
	engine = ProductQuery()
	engine.page_length = limit or 999999999
	engine.filters = query_filters
	data = engine.query(fields={}, search_term=search_term, start=0, item_group=None)
	data["settings"] = get_shopping_cart_settings()

	suffix = data["settings"].get("price_display_suffix_custom") or ""

	for item in data["items"]:
		try:
			doc = frappe.get_cached_doc("Booking Resource", {"website_item": item["name"]})
			item["resource"] = doc.as_dict(
				no_private_properties=True, no_default_fields=True
			)  # TODO only keep specific fields
			item["resource"]["name"] = doc.name
			item["required_badges"] = [{"name": b.badge_type} for b in doc.badges]
			if cheapest := _get_cheapest_price(doc, data["settings"]):
				item.update(cheapest)
				item["formatted_resource_price"] = frappe._("From {0} {1} / {2}").format(
					cheapest.get("formatted_price"),
					suffix,
					frappe._(cheapest.get("uom")),
				)
			if n_seats := doc.simultaneous_bookings_allowed:
				item["formatted_number_of_seats"] = frappe._("{0} seats").format(n_seats)
		except frappe.DoesNotExistError:
			frappe.clear_last_message()

	return data


@frappe.whitelist(allow_guest=True)
def get_unavailabilities_for_resource(resource: str, start, end, uom=None):
	from bookings.bookings.doctype.resource_booking.resource_booking import _get_events, get_availabilities

	unavailabilities = set()

	start = max(getdate(start), getdate(nowdate()))
	end = max(start, getdate(end))

	if uom:
		availabilities = get_availabilities(resource=resource, start=start, end=end, uom=uom)
		date_map = {date: 0 for date in daterange(start, end)}
		for d in availabilities:
			if "remaining" in d and d.get("remaining") > 0:
				date_map[getdate(d["start"])] += 1
				date_map[getdate(d["end"])] += 1

		for day in date_map:
			if not date_map[day]:
				unavailabilities.add(day)

	else:
		for event in _get_events(start=start, end=end, resource=resource):
			for date in daterange(event["starts_on"], event["ends_on"]):
				unavailabilities.add(getdate(date))

	return list(unavailabilities)


def _get_cheapest_price(doc, settings):
	"""Return the price with the lowest rate across all configured UOMs."""
	cheapest = None
	for pricing in (doc.prices or []):
		price = get_resource_price(doc, settings, pricing.uom)
		if not price:
			continue
		if cheapest is None or price.get("price_list_rate", 0) < cheapest.get("price_list_rate", 0):
			cheapest = price
	return cheapest


def _get_slideshow_images(slideshow: str | None) -> list[dict]:
	if not slideshow:
		return []

	return frappe.get_all(
		"Website Slideshow Item",
		filters={"parent": slideshow},
		fields=["image", "heading"],
		order_by="idx",
	)


def daterange(start_date, end_date):
	for n in range(int((end_date - start_date).days) + 1):
		yield start_date + timedelta(n)
