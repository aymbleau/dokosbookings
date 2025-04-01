import frappe
from frappe.utils import nowdate

from bookings.bookings.doctype.item_booking.item_booking import get_events_for_calendar


@frappe.whitelist()
def get_data(*args, **kwargs):
	events = get_events_for_calendar(
		doctype="Item Booking",
		start=nowdate(),
		end=nowdate(),
		field_map={},
		filters=[["status", "in", ["Confirmed", "Not confirmed"]]],
		fields=None
	)

	return {
		"value": len(events),
		"fieldtype": "Int",
		"route": ["item-booking", "view", "planning"],
	}
