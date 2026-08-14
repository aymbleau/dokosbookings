import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	# `ignore_if_exists` guards the target, not a missing source: a migrate that failed after
	# the rename committed leaves no "Item Booking" to rename, and the retry dies here before
	# reaching the field renames and the Custom Field migration below.
	if frappe.db.exists("DocType", "Item Booking"):
		frappe.rename_doc("DocType", "Item Booking", "Resource Booking", ignore_if_exists=True)
	if frappe.db.exists("Report", "Item Booking Rate"):
		frappe.db.set_value("Report", "Item Booking Rate", "disabled", True)
	if frappe.db.exists("Dashboard Chart", "Item Booking Rate") and not frappe.db.exists(
		"Dashboard Chart", "Resource Booking Rate"
	):
		frappe.rename_doc(
			"Dashboard Chart", "Item Booking Rate", "Resource Booking Rate", ignore_if_exists=True
		)
	rename_field("Resource Booking", "parent_item_booking", "parent_resource_booking")
	rename_field("Quotation Item", "item_booking", "resource_booking")
	rename_field("Sales Order Item", "item_booking", "resource_booking")
	rename_field("Sales Invoice Item", "item_booking", "resource_booking")
	rename_field("Booking Credit Usage", "item_booking", "resource_booking")
	rename_field("Booking Availability", "item", "booking_resource")

	frappe.reload_doc("bookings", "doctype", "Booking Resource")

	# Move item fields to Booking Resource
	for field in ["calendar_section"]:
		custom_field = frappe.db.get_value(
			"Custom Field", dict(fieldname=field, is_system_generated=1, dt="Item")
		)
		if custom_field:
			frappe.delete_doc("Custom Field", custom_field)

	# Migrate values from Item custom fields to Booking Resource for ALL resources first,
	# then delete the Custom Fields. Deleting inside the loop would break subsequent iterations.
	for br in frappe.get_all("Booking Resource", fields=["name", "item"]):
		if frappe.db.get_value(
			"Custom Field", dict(fieldname="enable_item_booking", is_system_generated=1, dt="Item")
		):
			is_enabled = frappe.db.get_value("Item", br.item, "enable_item_booking")
			if not is_enabled:
				frappe.db.set_value("Booking Resource", br.name, "disabled", 1)

		if frappe.db.get_value(
			"Custom Field", dict(fieldname="google_calendar", is_system_generated=1, dt="Item")
		):
			calendar_name = frappe.db.get_value("Item", br.item, "google_calendar")
			frappe.db.set_value("Booking Resource", br.name, "google_calendar", calendar_name)

		if frappe.db.get_value(
			"Custom Field", dict(fieldname="calendar_color", is_system_generated=1, dt="Item")
		):
			calendar_color = frappe.db.get_value("Item", br.item, "calendar_color")
			frappe.db.set_value("Booking Resource", br.name, "calendar_color", calendar_color)

	for field in [
		"enable_item_booking",
		"simultaneous_bookings_allowed",
		"google_calendar",
		"calendar_color",
	]:
		if custom_field := frappe.db.get_value(
			"Custom Field", dict(fieldname=field, is_system_generated=1, dt="Item")
		):
			frappe.delete_doc("Custom Field", custom_field)

	# frappe.reload_doc("bookings", "doctype", "Booking Availability")
	# for booking_calendar in frappe.get_all("Booking Availability"):
	# 	item = frappe.get_value("Booking Availability", booking_calendar.name, "item")
	# 	resource = frappe.db.get_value("Booking Resource", dict(item=item))
	# 	if resource:
	# 		frappe.db.set_value("Booking Availability", booking_calendar.name, "booking_resource", resource)
