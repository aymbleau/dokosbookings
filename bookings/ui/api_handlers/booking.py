import json
from collections.abc import Iterable
from typing import TYPE_CHECKING, Literal

import frappe
from frappe import _
from frappe.desk.calendar import get_resource_ids
from frappe.query_builder import Order
from frappe.utils import get_datetime, get_fullname, now_datetime

from bookings.bookings.doctype.resource_booking.resource_booking import (
	ResourceBooking,
	_get_events,
	has_cancel_permission,
)
from bookings.bookings.utils import multicompany
from bookings.ui.utils import normalize_utc_to_system, pick, ui_get_party

if TYPE_CHECKING:
	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource


RESOURCE_KEY = "booking_resource"


@frappe.whitelist(allow_guest=True)
def list_bookings(limit: int = 0, filter_type: Literal["upcoming", "past"] | None = "upcoming") -> list[dict]:
	if frappe.session.user == "Guest":
		return []
	return _get_bookings(limit=limit, filter_type=filter_type)


def _get_bookings(limit: int = 0, filter_type: Literal["upcoming", "past"] | None = "upcoming") -> list[dict]:
	resource_booking = frappe.qb.DocType("Resource Booking")
	resource = frappe.qb.DocType("Booking Resource")
	party = ui_get_party()
	if not party:
		party = frappe._dict(doctype="_doesnotexist", name="_doesnotexist")

	query = (
		frappe.qb.from_(resource_booking)
		.left_join(resource)
		.on(resource_booking.booking_resource == resource.name)
		.select(
			resource_booking.name,
			resource_booking.booking_resource,
			resource_booking.status,
			resource_booking.starts_on,
			resource_booking.ends_on,
			resource_booking.name.as_("id"),
		)
		.select(resource.label, resource.image, resource.group, resource.item_group, resource.route)
		.where(
			(resource_booking.user == frappe.session.user)
			| ((resource_booking.party_type == party.doctype) & (resource_booking.party_name == party.name))
		)
		.where(resource_booking.status != "In cart")
	)

	if filter_type == "past":
		query = query.where(resource_booking.ends_on < now_datetime())
		query = query.orderby(resource_booking.starts_on, order=Order.desc)
	else:
		query = query.where(resource_booking.ends_on >= now_datetime())
		query = query.where(resource_booking.status != "Cancelled")
		query = query.orderby(resource_booking.starts_on, order=Order.asc)

	if limit:
		query = query.limit(limit)

	bookings = query.run(as_dict=True)

	return bookings


def _planning_hidden_from_guest() -> bool:
	"""The portal planning calendar can be restricted to logged-in users via Booking Settings."""
	return frappe.session.user == "Guest" and bool(
		frappe.db.get_single_value("Booking Settings", "planning_login_required")
	)


@frappe.whitelist(allow_guest=True)
def get_events_for_portal_calendar(start: str, end: str) -> list[dict]:
	if _planning_hidden_from_guest():
		return []

	# Customers only see bookings that block a slot, the desk calendar sees them all
	events = _get_events(
		normalize_utc_to_system(start),
		normalize_utc_to_system(end),
		filters={"booking_resource": ("is", "set")},
		fields=["all_day", RESOURCE_KEY, "starts_on", "ends_on", "name"],
	)

	return prepared_events(events)


def prepared_events(events: list[dict]) -> list[dict]:
	customer = ui_get_party()

	for event in events:
		event["start"] = (
			event["starts_on"]
			if event.get("doctype") != "Subscription"
			else get_datetime(event["starts_on"]).replace(hour=8)
		)
		event["end"] = (
			event["ends_on"]
			if event.get("doctype") != "Subscription"
			else get_datetime(event["ends_on"]).replace(hour=18)
		)
		event["id"] = event["name"]
		event["resourceId"] = event.get(RESOURCE_KEY)
		event["title"] = "Réservé"

		is_me = (event.get("user") == frappe.session.user) or (
			customer and event.get("customer") == customer.name
		)
		if is_me:
			event["backgroundColor"] = "var(--theme-primary)"
			event["title"] = get_fullname(event.get("user")) if event.get("user") else event.get("customer")

		if "color" in event:
			event.pop("color")

	return events


@frappe.whitelist(allow_guest=True)
def get_resources(doctype: str, resource: str, filters: str | None = None) -> list:
	parsed_filters = frappe.parse_json(filters) if filters else []

	# For booking resources, query directly to include all active resources (not just those with bookings)
	if resource == RESOURCE_KEY:
		if _planning_hidden_from_guest():
			return []
		return _get_booking_resources(parsed_filters)

	return get_resource_ids(
		doctype=doctype, resource=resource, filters=json.dumps(parsed_filters) if parsed_filters else None
	)


def _get_booking_resources(parsed_filters: list) -> list[dict]:
	resource_filters = {"disabled": 0, "published": 1}
	for filter_item in parsed_filters:
		if len(filter_item) >= 4 and filter_item[0] == "Booking Resource" and filter_item[1] == "item_group":
			resource_filters["item_group"] = filter_item[3]

	resources = frappe.get_all(
		"Booking Resource",
		filters=resource_filters,
		fields=["name as id", "label as title", "route", "item", "venue"],
		order_by="label",
	)
	resources = multicompany.filter_resources(resources)
	for r in resources:
		r.pop("item", None)
		r.pop("venue", None)

	# First price row's UOM is the default (per Booking Resource doctype convention)
	if resources:
		default_uoms = dict(
			frappe.get_all(
				"Booking Resource Pricing",
				filters={"parent": ("in", [r["id"] for r in resources]), "idx": 1},
				fields=["parent", "uom"],
				as_list=True,
			)
		)
		# UOM → duration in seconds via UOM Conversion Factor (UOM → minutes → seconds)
		unique_uoms = {u for u in default_uoms.values() if u}
		minute_uom = frappe.db.get_single_value("Booking Settings", "minute_uom")
		uom_minutes = {}
		if unique_uoms and minute_uom:
			uom_minutes = dict(
				frappe.get_all(
					"UOM Conversion Factor",
					filters={"from_uom": ("in", list(unique_uoms)), "to_uom": minute_uom},
					fields=["from_uom", "value"],
					as_list=True,
				)
			)
		for r in resources:
			uom = default_uoms.get(r["id"])
			r["default_uom"] = uom
			r["default_uom_duration"] = int(uom_minutes.get(uom, 0) * 60) if uom else 0

	return resources


@frappe.whitelist()
def get_booking(name: str) -> dict:
	doc: ResourceBooking = frappe.get_doc("Resource Booking", name)  # type: ignore
	if not doc.has_website_permission("read", frappe.session.user):
		raise frappe.DoesNotExistError

	base_fields = ["name", "title", "booking_resource", "status", "uom", "starts_on", "ends_on"]
	custom_fields: list[dict] = list(_iter_custom_fields(doc=doc))

	can_cancel = doc.can_be_cancelled() and has_cancel_permission(doc)
	out = {"data": {}, "custom_fields": [], "custom_actions": [], "can_cancel": can_cancel}

	for fieldname in base_fields:
		out["data"][fieldname] = doc.get(fieldname)

	for df in custom_fields:
		fieldname = df.get("fieldname")
		out["data"][fieldname] = df.get("value") or doc.get(fieldname)

		df2 = pick(df, ["fieldname", "fieldtype", "label"])
		df2["label"] = frappe._(df2.get("label"), context=doc.doctype)
		out["custom_fields"].append(df2)

	return out


def _iter_custom_fields(doc: ResourceBooking) -> Iterable[dict]:
	try:
		for hook in frappe.get_hooks("bookings_ui_get_extra_fields"):
			if not hook:
				continue
			res = frappe.call(hook, doc=doc)
			if not res:
				continue
			yield from res
	except Exception:
		if frappe.conf.developer_mode:
			raise
		# A failing hook must not break the booking page, but it has to be traceable.
		frappe.log_error(
			title="bookings_ui_get_extra_fields hook failed",
			reference_doctype=doc.doctype,
			reference_name=doc.name,
		)


@frappe.whitelist(allow_guest=True)
def get_availabilities_for_cart(resource: str, start: str, end: str, uom: str | None = None) -> list[dict]:
	from bookings.bookings.doctype.resource_booking.resource_booking import get_availabilities

	resource_doc: frappe._dict | None = frappe.db.get_value(
		"Booking Resource",
		resource,
		["published", "disabled", "calendar_display"],
		as_dict=True,
	)  # type: ignore

	if not (resource_doc and resource_doc.published and not resource_doc.disabled):
		return frappe.throw(frappe._("Unavailable"))

	# Check that the item is bookable and not hidden to Guest
	if (
		frappe.session.user == "Guest"
		and resource_doc.calendar_display == "Only show calendar to logged in users"
	):
		return []

	return get_availabilities(resource=resource, start=start, end=end, uom=uom)
