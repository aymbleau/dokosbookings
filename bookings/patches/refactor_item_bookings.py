import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	frappe.rename_doc("DocType", "Item Booking Calendars", "Resource Booking Calendars")
	frappe.rename_doc("DocType", "Item Booking Calendar", "Resource Booking Calendar")
	frappe.rename_doc("DocType", "Item Booking", "Resource Booking")
	if frappe.db.exists("Report", "Item Booking Rate"):
		frappe.db.set_value("Report", "Item Booking Rate", "disabled", True)
	if frappe.db.exists("Dashboard Chart", "Item Booking Rate") and not frappe.db.exists(
		"Dashboard Chart", "Resource Booking Rate"
	):
		frappe.rename_doc("Dashboard Chart", "Item Booking Rate", "Resource Booking Rate")
	rename_field("Resource Booking", "parent_item_booking", "parent_resource_booking")
	rename_field("Quotation Item", "item_booking", "resource_booking")
	rename_field("Sales Order Item", "item_booking", "resource_booking")
	rename_field("Sales Invoice Item", "item_booking", "resource_booking")
	rename_field("Booking Credit Usage", "item_booking", "resource_booking")
