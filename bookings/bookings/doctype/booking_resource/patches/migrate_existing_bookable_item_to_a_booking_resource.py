
import frappe
def execute():
	"""Migrate existing bookable item to a booking resource"""
	# Write your patch here.
	for item in frappe.get_all("Item", filters={"disabled": 0, "enable_item_booking": 1}):
		if frappe.db.exists("Booking Resource", dict(item=item.name)):
			doc = frappe.get_doc("Booking Resource", dict(item=item.name))

		else:
			doc = frappe.new_doc("Booking Resource")
			doc.item = item.name

		doc.save()
