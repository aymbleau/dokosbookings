import frappe


def execute():
	"""Fix parentfield for Booking Availability Slot rows orphaned by a bug in rename_availability.

	The rename_availability patch called rename_field for a Table field without validate=False,
	so the has_column() check returned early before updating parentfield. Child rows kept
	parentfield='booking_calendar' instead of 'slots'.

	If a user manually re-created their slots after migration, both old ('booking_calendar')
	and new ('slots') rows exist. In that case, delete the orphaned rows to avoid duplicates.
	"""
	orphaned = frappe.db.sql(
		"SELECT DISTINCT parent FROM `tabBooking Availability Slot` WHERE parentfield = 'booking_calendar'",
		as_dict=True,
	)

	if not orphaned:
		return

	for row in orphaned:
		has_new_slots = frappe.db.exists(
			"Booking Availability Slot",
			{"parent": row.parent, "parentfield": "slots"},
		)

		if has_new_slots:
			# User re-created slots manually — delete the orphaned rows
			frappe.db.sql(
				"DELETE FROM `tabBooking Availability Slot` WHERE parent = %s AND parentfield = 'booking_calendar'",
				row.parent,
			)
		else:
			# No manual re-creation — just fix the parentfield
			frappe.db.sql(
				"UPDATE `tabBooking Availability Slot` SET parentfield = 'slots' WHERE parent = %s AND parentfield = 'booking_calendar'",
				row.parent,
			)
