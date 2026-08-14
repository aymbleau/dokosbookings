import frappe


def execute():
	"""Drop the v4 `booking_resource` Custom Field so the v5 standard field owns the column.

	bookings v4 created the field on `Item Booking`, so it is named
	`Item Booking-booking_resource`. This patch runs in pre_model_sync, ahead of
	`refactor_item_bookings`, so deleting `Resource Booking-booking_resource` by name never
	matched anything and the duplicate survived until `migrate_item_booking_in_quotations`.

	Look it up by `{dt, fieldname}` instead, under both names: `rename_doc` rewrites the
	Custom Field's `dt` but not its `name`, so a site that has already been renamed still
	carries the old name with the new `dt`.

	Deleting a Custom Field issues no DDL, so the column and its values are untouched — the
	standard field simply adopts them once the model sync runs.
	"""
	for doctype in ("Item Booking", "Resource Booking"):
		name = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": "booking_resource"})
		if name:
			frappe.delete_doc("Custom Field", name, ignore_missing=True)
