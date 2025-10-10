import frappe


def execute():
	frappe.rename_doc("DocType", "Item Booking Calendar", "Resource Booking Calendar")
	frappe.rename_doc("DocType", "Item Booking", "Resource Booking")
	frappe.delete_doc("Report", "Item Booking Rate")
	frappe.rename_doc("Dashboard Chart", "Item Booking Rate", "Resource Booking Rate")
