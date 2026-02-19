import frappe


def execute():
	if not frappe.db.exists("DocType", "Venue Settings"):
		return

	_merge_singles_data()
	_rename_child_tables()
	_update_child_table_parent_references()
	_update_custom_field_references()

	frappe.cache.delete_value("venue_settings_enable_multi_companies")
	frappe.clear_cache()


def _merge_singles_data():
	"""Merge Venue Settings and old Booking Settings values into a single tabSingles set.

	Venue Settings fields take priority (they were the "main" settings DocType).
	Old Booking Settings fields fill in gaps for fields unique to that DocType.
	Both old DocType definitions are deleted so model sync can recreate
	"Booking Settings" from the merged JSON.
	"""
	venue_values = frappe.db.sql(
		"SELECT field, value FROM tabSingles WHERE doctype='Venue Settings'",
		as_dict=True,
	)
	booking_values = frappe.db.sql(
		"SELECT field, value FROM tabSingles WHERE doctype='Booking Settings'",
		as_dict=True,
	)

	# Delete both DocType definitions and data
	for dt in ("Venue Settings", "Booking Settings"):
		frappe.db.sql("DELETE FROM tabSingles WHERE doctype=%s", dt)
		frappe.db.sql("DELETE FROM tabDocField WHERE parent=%s", dt)
		frappe.db.sql("DELETE FROM tabDocPerm WHERE parent=%s", dt)
		frappe.db.sql("DELETE FROM tabDocType WHERE name=%s", dt)

	# Merge values: Venue Settings wins on conflict
	skip = {"doctype", "name", "modified", "creation", "owner", "modified_by", "docstatus", "idx"}
	merged = {}
	for row in venue_values:
		if row.field not in skip:
			merged[row.field] = row.value
	for row in booking_values:
		if row.field not in skip and row.field not in merged:
			merged[row.field] = row.value

	# Insert merged values under the new DocType name
	for field, value in merged.items():
		frappe.db.sql(
			"INSERT INTO tabSingles (doctype, field, value) VALUES (%s, %s, %s)",
			("Booking Settings", field, value),
		)


def _rename_child_tables():
	"""Rename child table database tables and delete old DocType definitions.

	Model sync will recreate the DocType definitions from the renamed JSON files.
	"""
	renames = {
		"Venue Cart Settings": "Booking Cart Settings",
		"Venue Units of Measure": "Booking Units of Measure",
		"Venue UOM Conversion": "Booking UOM Conversion",
		"Venue Selected Company": "Booking Selected Company",
	}
	for old_name, new_name in renames.items():
		if not frappe.db.exists("DocType", old_name):
			continue

		old_table = f"tab{old_name}"
		new_table = f"tab{new_name}"

		# Rename the database table if it exists
		if frappe.db.sql("SHOW TABLES LIKE %s", old_table):
			# Drop new table if it exists (stale from a previous partial migration)
			if frappe.db.sql("SHOW TABLES LIKE %s", new_table):
				frappe.db.sql(f"DROP TABLE `{new_table}`")
			frappe.db.sql_ddl(f"ALTER TABLE `{old_table}` RENAME TO `{new_table}`")

		# Delete old DocType definition (model sync creates from JSON)
		frappe.db.sql("DELETE FROM tabDocField WHERE parent=%s", old_name)
		frappe.db.sql("DELETE FROM tabDocPerm WHERE parent=%s", old_name)
		frappe.db.sql("DELETE FROM tabDocType WHERE name=%s", old_name)


def _update_child_table_parent_references():
	"""Update parenttype/parent in child table rows from Venue Settings to Booking Settings."""
	for table_name in (
		"tabBooking Cart Settings",
		"tabBooking Units of Measure",
		"tabBooking UOM Conversion",
		"tabBooking Portal Links",
	):
		if frappe.db.sql("SHOW TABLES LIKE %s", table_name):
			frappe.db.sql(
				f"UPDATE `{table_name}` SET parenttype='Booking Settings', parent='Booking Settings'"
				" WHERE parenttype='Venue Settings' OR parent='Venue Settings'"
			)


def _update_custom_field_references():
	"""Update custom fields on Item Group / Website Item that reference the old child table."""
	frappe.db.sql(
		"UPDATE `tabCustom Field` SET options='Booking Selected Company'"
		" WHERE options='Venue Selected Company'"
	)
