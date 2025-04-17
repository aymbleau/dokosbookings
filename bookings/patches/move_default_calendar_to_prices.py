import frappe


def execute():
	if not frappe.get_meta("Booking Resource").has_field("default_calendar"):
		return

	for booking_resource in frappe.get_all("Booking Resource", filters={"default_calendar": ("is", "set")}, fields=["default_calendar", "name"]):
		doc = frappe.get_doc("Booking Resource", booking_resource.name)
		for price in doc.prices:
			if not price.calendar:
				frappe.db.set_value("Booking Resource Pricing", price.name, "calendar", booking_resource.default_calendar)