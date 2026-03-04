import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	frappe.rename_doc(
		"DocType",
		"Resource Booking Calendars",
		"Availability Slot",
		ignore_if_exists=True,
	)
	frappe.rename_doc(
		"DocType",
		"Resource Booking Calendar Exception",
		"Availability Exception",
		ignore_if_exists=True,
	)
	frappe.rename_doc(
		"DocType",
		"Resource Booking Calendar",
		"Availability",
		ignore_if_exists=True,
	)

	frappe.reload_doc("bookings", "doctype", "Availability")
	rename_field("Availability", "calendar_title", "title")
	rename_field("Availability", "booking_calendar_section", "slots_section")
	rename_field("Availability", "booking_calendar_setup_button", "setup_button")
	rename_field("Availability", "booking_calendar", "slots")

	frappe.reload_doc("bookings", "doctype", "Booking Resource Pricing")
	rename_field("Booking Resource Pricing", "calendar", "availability")
