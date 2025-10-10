import frappe


def execute():
	for field in ["Resource Booking-booking_resource"]:
		frappe.delete_doc("Custom Field", field, ignore_missing=True)
