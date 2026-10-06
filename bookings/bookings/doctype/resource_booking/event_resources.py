# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""The resources booked for events, shown on the Event calendar (hover card and popover)."""

import frappe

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
