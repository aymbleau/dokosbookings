import frappe


def execute():
	"""Fix Google Calendar references left behind by the Item Booking → Resource Booking rename."""
	rename_custom_field()
	fix_reference_document()
	recover_booking_resource_google_calendar()


def rename_custom_field():
	"""Rename the booking_item_code custom field on Google Calendar to booking_resource."""
	old_field = frappe.db.get_value(
		"Custom Field",
		{"dt": "Google Calendar", "fieldname": "booking_item_code"},
	)
	if not old_field:
		return

	if frappe.db.exists("Custom Field", {"dt": "Google Calendar", "fieldname": "booking_resource"}):
		frappe.delete_doc("Custom Field", old_field)
		return

	# Collect data BEFORE renaming the column, otherwise the old fieldname is gone
	gc = frappe.qb.DocType("Google Calendar")
	rows = (
		frappe.qb.from_(gc)
		.select(gc.name, gc.booking_item_code)
		.where(gc.booking_item_code.isnotnull() & (gc.booking_item_code != ""))
		.run(as_dict=True)
	)

	frappe.db.rename_column("Google Calendar", "booking_item_code", "booking_resource")
	frappe.db.set_value(
		"Custom Field",
		old_field,
		{
			"fieldname": "booking_resource",
			"options": "Booking Resource",
			"label": "Booking Resource",
		},
	)

	for row in rows:
		resource = frappe.db.get_value("Booking Resource", {"item": row.booking_item_code})
		if resource:
			frappe.db.set_value("Google Calendar", row.name, "booking_resource", resource)

	frappe.clear_cache(doctype="Google Calendar")


def fix_reference_document():
	"""frappe.rename_doc updates Link fields but not Select fields, so the stored
	value 'Item Booking' was never changed to 'Resource Booking'."""
	frappe.db.set_value(
		"Google Calendar",
		{"reference_document": "Item Booking"},
		"reference_document",
		"Resource Booking",
	)


def recover_booking_resource_google_calendar():
	"""Recover google_calendar links missed by refactor_item_bookings (bug: Custom Field
	was deleted inside the loop, so only the first Booking Resource was migrated)."""
	orphaned = frappe.get_all(
		"Booking Resource",
		filters={"google_calendar": ("is", "not set"), "disabled": 0},
		fields=["name", "item"],
	)

	for br in orphaned:
		# Reconstruct from existing Resource Bookings that reference a Google Calendar
		gcal = frappe.db.get_value(
			"Resource Booking",
			{"booking_resource": br.name, "google_calendar": ("is", "set")},
			"google_calendar",
		)
		if not gcal and br.item:
			# Fall back to the Item table if the column still exists
			try:
				item = frappe.qb.DocType("Item")
				result = (
					frappe.qb.from_(item)
					.select(item.google_calendar)
					.where(
						(item.name == br.item)
						& item.google_calendar.isnotnull()
						& (item.google_calendar != "")
					)
					.run()
				)
				gcal = result[0][0] if result else None
			except Exception:
				pass

		if not gcal:
			continue

		frappe.db.set_value("Booking Resource", br.name, "google_calendar", gcal)

		if not frappe.db.get_value("Booking Resource", br.name, "calendar_color"):
			color = frappe.db.get_value(
				"Resource Booking",
				{"booking_resource": br.name, "color": ("is", "set")},
				"color",
			)
			if color:
				frappe.db.set_value("Booking Resource", br.name, "calendar_color", color)
