import frappe


def execute():
	"""Fix parentfield for Booking Availability Slot rows orphaned by a bug in rename_availability.

	The rename_availability patch called rename_field for a Table field without validate=False,
	so the has_column() check returned early before updating parentfield. Child rows kept
	parentfield='booking_calendar' instead of 'slots'.

	If a user manually re-created their slots after migration, both old ('booking_calendar')
	and new ('slots') rows exist. In that case, delete the orphaned rows to avoid duplicates.
	"""
	bas = frappe.qb.DocType("Booking Availability Slot")
	orphaned = (
		frappe.qb.from_(bas)
		.select(bas.parent)
		.distinct()
		.where(bas.parentfield == "booking_calendar")
		.run(as_dict=True)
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
			(
				frappe.qb.from_(bas)
				.delete()
				.where((bas.parent == row.parent) & (bas.parentfield == "booking_calendar"))
				.run()
			)
		else:
			# No manual re-creation — just fix the parentfield
			(
				frappe.qb.update(bas)
				.set(bas.parentfield, "slots")
				.where((bas.parent == row.parent) & (bas.parentfield == "booking_calendar"))
				.run()
			)
