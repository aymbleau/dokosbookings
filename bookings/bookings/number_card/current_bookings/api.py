import frappe
from frappe.utils import now_datetime

from bookings.bookings.doctype.resource_booking.resource_booking import get_events_for_calendar


@frappe.whitelist()
def get_data(*args, **kwargs):
	events = get_events_for_calendar(
		doctype="Resource Booking",
		start=now_datetime(),
		end=now_datetime(),
		field_map={},
		filters=[["status", "in", ["Confirmed", "Not confirmed"]]],
		fields=None
	)

	return {
		"value": len(events),
		"fieldtype": "Int",
		"route": ["item-booking", "view", "planning"],
	}
