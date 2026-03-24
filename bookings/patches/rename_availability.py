import frappe
from frappe.model.utils.rename_field import rename_field


def _rename_doctype(old_name: str, new_name: str, v4_name: str | None = None):
	"""Rename a DocType, falling back to its v4 name if the expected name doesn't exist."""
	if frappe.db.exists("DocType", new_name):
		return
	source = old_name if frappe.db.exists("DocType", old_name) else v4_name
	if source and frappe.db.exists("DocType", source):
		frappe.rename_doc("DocType", source, new_name, ignore_if_exists=True)


def execute():
	_rename_doctype(
		"Item Booking Calendars", "Booking Availability Slot", v4_name="Item Booking Calendars"
	)
	_rename_doctype(
		"Item Booking Calendar Exception",
		"Booking Availability Exception",
		v4_name="Item Booking Calendar Exception",
	)
	_rename_doctype("Item Booking Calendar", "Booking Availability", v4_name="Item Booking Calendar")

	frappe.reload_doc("bookings", "doctype", "booking_availability")
	rename_field("Booking Availability", "calendar_title", "title")
	rename_field("Booking Availability", "booking_calendar_section", "slots_section")
	rename_field("Booking Availability", "booking_calendar_setup_button", "setup_button")
	# validate=False: Table fields have no DB column on the parent, so the
	# has_column() check in rename_field returns early before updating parentfield.
	rename_field("Booking Availability", "booking_calendar", "slots", validate=False)

	frappe.reload_doc("bookings", "doctype", "booking_resource_pricing")
	rename_field("Booking Resource Pricing", "calendar", "availability")
