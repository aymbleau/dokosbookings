from collections import defaultdict
from datetime import timedelta
from typing import TYPE_CHECKING

import frappe
from frappe.utils.data import get_weekdays, getdate, nowdate

from bookings.bookings.shopping_cart.settings import get_shopping_cart_settings
from bookings.bookings.utils.web_prices import get_resource_price
from bookings.ui.api_handlers.book import custform_get_custom_fields

if TYPE_CHECKING:
	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource

# Maps the Booking Availability Slot day name to the JavaScript Date.getDay()
# index (0 = Sunday … 6 = Saturday) used by the front-end calendar.
WEEKDAY_TO_JS_INDEX = {
	"Sunday": 0,
	"Monday": 1,
	"Tuesday": 2,
	"Wednesday": 3,
	"Thursday": 4,
	"Friday": 5,
	"Saturday": 6,
}


@frappe.whitelist(allow_guest=True)
def list_resources(limit=0):
	return [x for x in _get_resources(limit=limit)["items"] if x.get("resource")]


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_resource(route: str):
	resource = _get_resource_by_route(route)
	can_write = resource.has_permission("write")
	if not can_write and not resource.published:
		raise frappe.DoesNotExistError

	perms = None
	if can_write:
		perms = {"write": True}

	# Web data is mastered on the Booking Resource (no Website Item dependency).
	website_item_data = frappe._dict(
		{
			"name": None,
			"route": resource.route,
			"website_image": resource.image,
			"web_item_name": resource.label,
			"description": resource.description,
			"web_long_description": resource.html_description,
		}
	)

	venue = None
	if v := resource.get("venue"):
		venue = {
			"id": v,
			"name": v,
			"label": frappe.get_cached_value("Booking Venue", v, "label"),
		}

	from bookings.bookings.doctype.booking_badge.booking_badge import get_badge_grant_routes_bulk

	badges = []
	if resource_badges := [b.badge_type for b in resource.badges]:
		routes_by_badge = get_badge_grant_routes_bulk(resource_badges)
		for badge in frappe.get_all(
			"Booking Badge Type", filters={"name": ("in", resource_badges)}, fields=["name"]
		):
			badge.grant_routes = routes_by_badge.get(badge.name) or {
				"badge_type": badge.name,
				"lms_course": None,
				"upcoming_events": [],
			}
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
		"website_item": None,
		"website_item_data": website_item_data,
		"slideshow_images": slideshow_images,
		"can_write": can_write,
		"services": resource.render_services(),
		"prices": _price_payload(resource),
		"contracts": resource.grab_contract_types(),
		"schedule": get_schedule(route),
		"venue": venue,
		"calendar_display": resource.calendar_display,
		"custom_fields": custform_get_custom_fields(resource),
		"badges": badges,
		"_perms": perms,
	}


def _availability_calendars(resource) -> list[str]:
	"""Names of the Booking Availability calendars referenced by the resource's prices."""
	return list({p.availability for p in resource.prices if p.get("availability")})


def _weekdays_by_calendar(cals: list[str]) -> dict[str, list[int]]:
	"""Map each Booking Availability calendar to the weekday indices it has slots on
	(0 = Sunday … 6 = Saturday). Lets each price's picker offer only its bookable days."""
	if not cals:
		return {}
	rows = frappe.get_all(
		"Booking Availability Slot", filters={"parent": ("in", cals)}, fields=["parent", "day"]
	)
	by_cal = defaultdict(set)
	for row in rows:
		if row.day in WEEKDAY_TO_JS_INDEX:
			by_cal[row.parent].add(WEEKDAY_TO_JS_INDEX[row.day])
	return {cal: sorted(days) for cal, days in by_cal.items()}


def _price_payload(resource) -> list[dict]:
	"""Website prices with their bookable weekdays attached (per the price's own
	availability calendar), sorted cheapest first."""
	weekdays_by_cal = _weekdays_by_calendar(_availability_calendars(resource))
	prices = [
		{
			**x.__dict__,
			"from_uom_label": frappe._(x.from_uom),
			# The availability calendar lives on the underlying price row (price_doc).
			"available_weekdays": weekdays_by_cal.get((x.price_doc or {}).get("availability"), []),
		}
		for x in resource.get_website_prices()
	]
	return sorted(prices, key=lambda p: (p.get("price_doc") or {}).get("rate") or 0)


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_schedule(route: str):
	resource = _get_resource_by_route(route)
	if not resource.published:
		return []

	cals = _availability_calendars(resource)
	if not cals:
		return []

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


def _get_resource_by_route(route: str):
	name = frappe.db.get_value("Booking Resource", {"route": route})
	if not name:
		name = route
	try:
		resource: "BookingResource" = frappe.get_cached_doc("Booking Resource", name)  # type: ignore
		return resource
	except Exception:
		raise frappe.DoesNotExistError


def _get_resources(filters=None, limit=0):
	"""Native listing of published booking resources (no webshop ProductQuery)."""
	filters = frappe.parse_json(filters) if filters else {}

	query_filters = {"disabled": 0, "published": 1, "item": ("is", "set")}
	if filters.get("item_groups"):
		query_filters["item_group"] = ("in", filters.get("item_groups"))

	resource_names = frappe.get_all(
		"Booking Resource",
		filters=query_filters,
		pluck="name",
		order_by="label asc",
		limit=limit or None,
	)

	settings = get_shopping_cart_settings()
	suffix = settings.get("price_display_suffix_custom") or ""
	search_term = (filters.get("search") or "").strip().lower()

	items = []
	for name in resource_names:
		doc = frappe.get_cached_doc("Booking Resource", name)

		if search_term and not (
			search_term in (doc.label or "").lower() or search_term in (doc.html_description or "").lower()
		):
			continue

		item = {
			"name": doc.name,
			"item_code": doc.item,
			"item_name": doc.label,
			"web_item_name": doc.label,
			"website_image": doc.image,
			"item_group": doc.item_group,
			"web_long_description": doc.html_description,
			"route": doc.route,
			"resource": doc.as_dict(
				no_private_properties=True, no_default_fields=True
			),  # TODO only keep specific fields
			"required_badges": [{"name": b.badge_type} for b in doc.badges],
		}
		item["resource"]["name"] = doc.name

		if cheapest := _get_cheapest_price(doc, settings):
			item.update(cheapest)
			item["formatted_resource_price"] = frappe._("From {0} {1} / {2}").format(
				cheapest.get("formatted_price"),
				suffix,
				frappe._(cheapest.get("uom")),
			)
		if n_seats := doc.simultaneous_bookings_allowed:
			item["formatted_number_of_seats"] = frappe._("{0} seats").format(n_seats)

		items.append(item)

	return {"items": items, "settings": settings}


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
	for pricing in doc.prices or []:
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
