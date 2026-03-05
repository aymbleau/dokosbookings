import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	frappe.rename_doc(
		"DocType",
		"Resource Booking Calendars",
		"Booking Availability Slot",
		ignore_if_exists=True,
	)
	frappe.rename_doc(
		"DocType",
		"Resource Booking Calendar Exception",
		"Booking Availability Exception",
		ignore_if_exists=True,
	)
	frappe.rename_doc(
		"DocType",
		"Resource Booking Calendar",
		"Booking Availability",
		ignore_if_exists=True,
	)

	frappe.reload_doc("bookings", "doctype", "booking_availability")
	rename_field("Booking Availability", "calendar_title", "title")
	rename_field("Booking Availability", "booking_calendar_section", "slots_section")
	rename_field("Booking Availability", "booking_calendar_setup_button", "setup_button")
	rename_field("Booking Availability", "booking_calendar", "slots")

	frappe.reload_doc("bookings", "doctype", "booking_resource_pricing")
	rename_field("Booking Resource Pricing", "calendar", "availability")
