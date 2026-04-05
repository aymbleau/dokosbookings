import frappe


def set_link_to_resource(doc, *args, **kwargs):
	if doc.item:
		doc.booking_resource = frappe.db.get_value("Booking Resource", {"item": doc.item})

		if frappe.db.get_single_value("Neop Integration Settings", "enabled"):
			doc.neop_area_id = frappe.db.get_value("Booking Resource", doc.booking_resource, "neop_area_id")


def on_cart_item_removal(quotation, quotation_items, request_args):
	kept = set(it.name for it in quotation_items)
	prev = quotation.get("items", {"resource_booking": ("!=", None)})
	for it in prev:
		if it.name not in kept:
			frappe.delete_doc("Resource Booking", it.resource_booking, ignore_permissions=True, force=True)
