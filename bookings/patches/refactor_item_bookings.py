import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	frappe.rename_doc("DocType", "Item Booking Calendars", "Resource Booking Calendars")
	frappe.rename_doc("DocType", "Item Booking Calendar", "Resource Booking Calendar")
	frappe.rename_doc("DocType", "Item Booking", "Resource Booking")
	frappe.delete_doc("Report", "Item Booking Rate")
	frappe.rename_doc("Dashboard Chart", "Item Booking Rate", "Resource Booking Rate")
	rename_field("Resource Booking", "parent_item_booking", "parent_resource_booking")
