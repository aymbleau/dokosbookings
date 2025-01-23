import frappe


def set_link_to_resource(doc, *args, **kwargs):
	if doc.item:
		doc.booking_resource = frappe.db.get_value("Booking Resource", {"item": doc.item})
