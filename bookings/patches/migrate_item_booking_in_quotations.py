import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	for dt in ("Quotation Item", "Sales Order Item"):
		if frappe.db.has_column(dt, "item_booking"):
			rename_field(dt, "item_booking", "resource_booking")

	custom_field = frappe.db.get_value(
		"Custom Field", {"dt": "Resource Booking", "fieldname": "booking_resource"}
	)
	if custom_field:
		frappe.delete_doc("Custom Field", custom_field)


	frappe.db.set_single_value("Booking Settings", "not_confirmed_bookings_block_slot", 1)