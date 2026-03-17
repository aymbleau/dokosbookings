import frappe


def set_link_to_resource(doc, *args, **kwargs):
	if doc.item:
		doc.booking_resource = frappe.db.get_value("Booking Resource", {"item": doc.item})

		if frappe.db.get_single_value("Neop Integration Settings", "enabled"):
			doc.neop_area_id = frappe.db.get_value("Booking Resource", doc.booking_resource, "neop_area_id")


def sync_booking_dates(doc, method=None):
	"""Sync starts_on/ends_on from linked Resource Bookings to item rows."""
	booking_names = [d.resource_booking for d in doc.items if d.resource_booking]
	if not booking_names:
		return

	dates_by_name = {
		r.name: r
		for r in frappe.get_all(
			"Resource Booking",
			filters={"name": ("in", booking_names)},
			fields=["name", "starts_on", "ends_on"],
		)
	}

	for item in doc.items:
		if item.resource_booking and (booking := dates_by_name.get(item.resource_booking)):
			item.booking_starts_on = booking.starts_on
			item.booking_ends_on = booking.ends_on


def on_cart_item_removal(quotation, quotation_items, request_args):
	kept = set(it.name for it in quotation_items)
	prev = quotation.get("items", {"resource_booking": ("!=", None)})
	for it in prev:
		if it.name not in kept:
			frappe.delete_doc("Resource Booking", it.resource_booking, ignore_permissions=True, force=True)
