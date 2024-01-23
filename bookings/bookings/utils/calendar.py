import frappe


def get_item_booking_calendar(item: str | None = None, uom: str | None = None):
	# Find Booking Resource for the item
	if item:
		resource = frappe.db.get_value(
			"Booking Resource", {"item": item}, ["name", "schedule"], as_dict=True
		)
		if resource and resource.schedule:
			return resource.schedule
