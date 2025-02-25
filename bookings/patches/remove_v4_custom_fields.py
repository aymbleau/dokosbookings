import frappe


def execute():
	for field in ["Item Booking-booking_resource"]:
		frappe.delete_doc("Custom Field", field, ignore_missing=True)
