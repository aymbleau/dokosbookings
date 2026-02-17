from typing import TYPE_CHECKING

import frappe

if TYPE_CHECKING:
	from erpnext.setup.doctype.uom.uom import UOM


def bookings_generate_uom(label: str, duration_in_minutes: int, only_generate_uom=False) -> str:
	"""Generate a UOM for a booking resource."""

	if frappe.db.exists("UOM", label):
		uom_doc: "UOM" = frappe.get_doc("UOM", label)
	else:
		uom_doc: "UOM" = frappe.new_doc("UOM")
		uom_doc.uom_name = label
		uom_doc.must_be_whole_number = 1
		uom_doc.save()

	if only_generate_uom:
		return uom_doc.name

	if frappe.db.exists("UOM Category", "Time (Booking)"):
		category = frappe.get_doc("UOM Category", "Time (Booking)")
	else:
		category = frappe.new_doc("UOM Category")
		category.category_name = "Time (Booking)"
		category.save()

	minute_uom_name = frappe.db.get_single_value("Booking Settings", "minute_uom")

	if not frappe.db.exists(
		"UOM Conversion Factor",
		{
			"category": category.name,
			"from_uom": uom_doc.name,
			"to_uom": minute_uom_name,
		},
	):
		conversion = frappe.new_doc("UOM Conversion Factor")
		conversion.category = category.name
		conversion.from_uom = uom_doc.name
		conversion.to_uom = minute_uom_name
		conversion.value = duration_in_minutes
		conversion.save()

	return uom_doc.name
