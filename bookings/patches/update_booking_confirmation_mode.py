import frappe

def execute():
	if frappe.db.get_single_value("Venue Settings", "confirm_booking_after_payment"):
		frappe.db.set_value("Venue Settings","Venue Settings", "portal_booking_confirmation_mode", "On Payment")
