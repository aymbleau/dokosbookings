import frappe

from bookings.install import add_custom_fields


def execute():
	add_custom_fields()

	for sub in frappe.get_all("Subscription Plan Detail", filters={"booked_item": ("is", "set")}, fields=["name", "booked_item"]):
		booking_resource = frappe.db.get_value("Booking Resource", dict(item=sub.booked_item))
		if booking_resource:
			frappe.db.set_value("Subscription Plan Detail", sub.name, "booking_resource", booking_resource, update_modified=False)