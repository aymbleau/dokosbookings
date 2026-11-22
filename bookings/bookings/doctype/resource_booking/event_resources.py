# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""The resources booked for events, shown on the Event calendar (hover card and popover)."""

import frappe
from frappe import _
from frappe.utils import get_datetime, strip_html

MAX_EVENTS = 500


@frappe.whitelist()
def get_event_resources(events: list[str] | str) -> dict[str, list[dict]]:
	"""Return the active resource bookings of each event, keyed by event name.

	Cancelled bookings are left out. Each booking carries the resource image, for the
	calendar cards. Only the bookings the user can read are returned.
	"""
	events = frappe.parse_json(events) if isinstance(events, str) else events
	events = list(dict.fromkeys(events or []))[:MAX_EVENTS]
	if not events:
		return {}

	bookings = frappe.get_list(
		"Resource Booking",
		filters={"event": ["in", events], "status": ["!=", "Cancelled"]},
		fields=["name", "event", "booking_resource", "starts_on", "ends_on", "status"],
		order_by="starts_on asc",
	)
	images = get_resource_images({booking.booking_resource for booking in bookings})

	resources: dict[str, list[dict]] = {}
	for booking in bookings:
		booking.image = images.get(booking.booking_resource)
		resources.setdefault(booking.event, []).append(booking)
	return resources


def get_resource_images(resources: set[str]) -> dict[str, str]:
	resources.discard(None)
	if not resources:
		return {}

	return dict(
		frappe.get_all(
			"Booking Resource",
			filters={"name": ["in", list(resources)], "image": ["is", "set"]},
			fields=["name", "image"],
			as_list=True,
		)
	)


@frappe.whitelist()
def copy_bookings_from_event(source_event: str, target_event: str) -> dict[str, list[dict]]:
	"""Book on the target event the resources booked on the source event.

	Each booking keeps its offset and duration relative to the start of its event, and is
	created as "Not confirmed". A resource that cannot be booked on the new dates is skipped:
	the other ones are still copied. Returns the copied and the skipped resources, with the reason.
	"""
	frappe.only_for("Desk User")
	if source_event == target_event:
		frappe.throw(_("Choose another event to copy the bookings from."))

	source = frappe.get_doc("Event", source_event)
	source.check_permission("read")
	target = frappe.get_doc("Event", target_event)
	target.check_permission("write")
	# Checked once here: a refusal inside the copy loop would only show as skipped resources.
	frappe.has_permission("Resource Booking", "create", throw=True)

	bookings = frappe.get_list(
		"Resource Booking",
		filters={
			"event": source.name,
			"status": ["!=", "Cancelled"],
			"parent_resource_booking": ["is", "not set"],
		},
		fields=[
			"booking_resource",
			"starts_on",
			"ends_on",
			"all_day",
			"uom",
			"user",
			"sync_with_google_calendar",
		],
		order_by="starts_on asc",
	)

	copied, skipped = [], []
	for booking in bookings:
		try:
			frappe.db.savepoint("copy_event_booking")
			doc = _book_for_target_event(booking, source, target)
			copied.append({"booking_resource": booking.booking_resource, "name": doc.name})
		except Exception as e:
			frappe.db.rollback(save_point="copy_event_booking")
			skipped.append({"booking_resource": booking.booking_resource, "reason": strip_html(str(e))})
	# The reasons are returned in the summary: no separate dialog for each skipped resource.
	frappe.clear_messages()

	return {"copied": copied, "skipped": skipped}


def _book_for_target_event(booking, source, target):
	offset = get_datetime(booking.starts_on) - get_datetime(source.starts_on)
	duration = get_datetime(booking.ends_on) - get_datetime(booking.starts_on)
	starts_on = get_datetime(target.starts_on) + offset

	return frappe.get_doc(
		{
			"doctype": "Resource Booking",
			"booking_resource": booking.booking_resource,
			"starts_on": starts_on,
			"ends_on": starts_on + duration,
			"all_day": booking.all_day,
			"uom": booking.uom,
			"user": booking.user,
			"status": "Not confirmed",
			"event": target.name,
			"sync_with_google_calendar": booking.sync_with_google_calendar,
		}
	).insert()
