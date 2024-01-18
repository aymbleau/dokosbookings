import frappe

from bookings.bookings.utils.uom import bookings_generate_uom


@frappe.whitelist()
def create_time_uom(label: str, duration_in_seconds: int):
	# Generate a UOM document, with its conversion factor set to the duration in seconds
	return bookings_generate_uom(label, duration_in_minutes=(duration_in_seconds // 60))
