import frappe

def execute():
	# Find Resource Bookings that have a booking_resource but missing resource_group
	bookings = frappe.get_all(
		"Resource Booking",
		filters=[["resource_group", "is", "not set"], ["booking_resource", "is", "set"]],
		fields=["name", "booking_resource"]
	)
	
	if not bookings:
		return

	# Map them to update efficiently
	for b in bookings:
		group = frappe.db.get_value("Booking Resource", b.booking_resource, "group")
		if group:
			frappe.db.set_value("Resource Booking", b.name, "resource_group", group, update_modified=False)
