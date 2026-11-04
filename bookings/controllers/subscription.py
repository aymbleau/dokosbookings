import frappe
from frappe.utils import cint


def after_subscription_mapping(doc, method, source_doc):
	for plan in doc.plans:
		if booked_item := frappe.db.get_value("Item", plan.get("item_code"), "booked_item"):
			plan.booked_item = booked_item
			if not plan.get("booking_resource"):
				plan.booking_resource = frappe.db.get_value("Booking Resource", {"item": booked_item})


def set_booked_places(doc, method=None):
	"""Show on each plan line the number of places it books: one place per unit of quantity."""
	for plan in doc.plans:
		plan.booked_places = max(cint(plan.qty), 1) if plan.get("booking_resource") else 0
