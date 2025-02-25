import frappe


def after_subscription_mapping(doc, method, source_doc):
	for plan in doc.plans:
		if booked_item := frappe.db.get_value("Item", plan.get("item_code"), "booked_item"):
			plan.booked_item = booked_item
