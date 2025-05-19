import frappe


def execute():
	settings = frappe.get_single("Booking Settings")
	settings.orders_enabled = True
	settings.invoices_enabled = True
	settings.contracts_enabled = True
	settings.insert()