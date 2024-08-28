import frappe

def execute():
	for resource in frappe.get_all("Booking Resource", filters={"hide_calendar_from_guests": 1}):
		frappe.db.set_value("Booking Resource", resource.name, "calendar_display", "Only show calendar to logged in users")