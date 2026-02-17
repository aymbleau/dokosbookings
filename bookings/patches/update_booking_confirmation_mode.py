import frappe
from frappe.utils import cint


def execute():
	if cint(frappe.db.get_value("Booking Settings", "Booking Settings", "confirm_booking_after_payment")): # type: ignore
		frappe.db.set_single_value("Booking Settings", "portal_booking_confirmation_mode", "On Payment")

	else:
		frappe.db.set_single_value("Booking Settings", "portal_booking_confirmation_mode", "On Order")

	frappe.db.set_single_value("Booking Settings", "desk_booking_confirmation_mode", "Never")
