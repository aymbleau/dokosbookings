import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	if not frappe.db.has_column("Booking Credit Type Conversions", "item"):
		return

	frappe.reload_doc("bookings", "doctype", "booking_credit_type_conversions")
	rename_field("Booking Credit Type Conversions", "item", "booking_resource")

	# Resolve Item codes to Booking Resource names
	for row in frappe.get_all(
		"Booking Credit Type Conversions",
		filters={"booking_resource": ("is", "set")},
		fields=["name", "booking_resource"],
	):
		resource = frappe.db.get_value("Booking Resource", {"item": row.booking_resource})
		if resource:
			frappe.db.set_value(
				"Booking Credit Type Conversions",
				row.name,
				"booking_resource",
				resource,
				update_modified=False,
			)
		else:
			frappe.log_error(
				title="credit_conversion_item_to_resource: unresolvable item reference",
				message=(
					f"Conversion row {row.name!r} referenced item {row.booking_resource!r}, "
					"which has no matching Booking Resource. The row has been deleted."
				),
			)
			frappe.db.delete("Booking Credit Type Conversions", {"name": row.name})
