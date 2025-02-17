import frappe


def execute():
	if not frappe.db.exists("Booking Credit Allocation Rules"):
		return

	frappe.reload_doc("Bookings", "Booking Credit Allocation Rule")

	for rule in frappe.get_all("Booking Credit Allocation Rules", fields=["name", "parent"]):
		if frappe.db.exists("Subscription", rule.parent):
			doc = frappe.get_doc("Subscription", rule.parent)
			for alloc in doc.booking_credits_allocation:
				new_alloc = frappe.new_doc("Booking Credit Allocation Rule")
				new_alloc.subscription = doc.name
				new_alloc.booking_credit_type = alloc.booking_credit_type
				new_alloc.quantity = alloc.quantity
				new_alloc.recurrence = alloc.recurrence
				new_alloc.expiration_days = alloc.expiration_days
				new_alloc.insert(ignore_permissions=True)