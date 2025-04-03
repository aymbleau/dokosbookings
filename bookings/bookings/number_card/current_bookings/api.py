import frappe
from erpnext.venue.doctype.item_booking.item_booking import get_events_for_calendar
from frappe.utils import now_datetime


@frappe.whitelist()
def get_data(*args, **kwargs):
	events = get_events_for_calendar(
		doctype="Item Booking",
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
