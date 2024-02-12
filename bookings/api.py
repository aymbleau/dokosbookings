import frappe

from bookings.bookings.utils.uom import bookings_generate_uom


@frappe.whitelist()
def create_time_uom(label: str, duration_in_seconds: int):
	# Generate a UOM document, with its conversion factor set to the duration in seconds
	return bookings_generate_uom(label, duration_in_minutes=(duration_in_seconds // 60))


@frappe.whitelist()
def grab_contract_types(booking_resource: str):
	return frappe.get_all(
		"Booking Contract Type",
		filters=[
			["Booking Contract Resources", "booking_resource", "=", booking_resource],
		],
		pluck="name",
		order_by="name",
	)
