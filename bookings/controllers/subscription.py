import frappe


def after_subscription_mapping(doc, method, source_doc):
	for item in doc.items:
		if booked_item := frappe.db.get_value("Item", item.get("item_code"), "booked_item"):
			item.booked_item = booked_item
