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
	singles = frappe.qb.DocType("Singles")
	venue_values = (
		frappe.qb.from_(singles)
		.select(singles.field, singles.value)
		.where(singles.doctype == "Venue Settings")
		.run(as_dict=True)
	)
	booking_values = (
		frappe.qb.from_(singles)
		.select(singles.field, singles.value)
		.where(singles.doctype == "Booking Settings")
		.run(as_dict=True)
	)

	df = frappe.qb.DocType("DocField")
	dp = frappe.qb.DocType("DocPerm")
	dt_table = frappe.qb.DocType("DocType")

	# Delete both DocType definitions and data
	for dt in ("Venue Settings", "Booking Settings"):
		frappe.qb.from_(singles).delete().where(singles.doctype == dt).run()
		frappe.qb.from_(df).delete().where(df.parent == dt).run()
		frappe.qb.from_(dp).delete().where(dp.parent == dt).run()
		frappe.qb.from_(dt_table).delete().where(dt_table.name == dt).run()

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
		(
			frappe.qb.into(singles)
			.columns(singles.doctype, singles.field, singles.value)
			.insert("Booking Settings", field, value)
			.run()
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

	df = frappe.qb.DocType("DocField")
	dp = frappe.qb.DocType("DocPerm")
	dt_table = frappe.qb.DocType("DocType")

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
		frappe.qb.from_(df).delete().where(df.parent == old_name).run()
		frappe.qb.from_(dp).delete().where(dp.parent == old_name).run()
		frappe.qb.from_(dt_table).delete().where(dt_table.name == old_name).run()


def _update_child_table_parent_references():
	"""Update parenttype/parent in child table rows from Venue Settings to Booking Settings."""
	for table_name in (
		"tabBooking Cart Settings",
		"tabBooking Units of Measure",
		"tabBooking UOM Conversion",
		"tabBooking Portal Links",
	):
		if frappe.db.sql("SHOW TABLES LIKE %s", table_name):
			tbl = frappe.qb.Table(table_name)
			(
				frappe.qb.update(tbl)
				.set(tbl.parenttype, "Booking Settings")
				.set(tbl.parent, "Booking Settings")
				.where((tbl.parenttype == "Venue Settings") | (tbl.parent == "Venue Settings"))
				.run()
			)


def _update_custom_field_references():
	"""Update custom fields on Item Group / Website Item that reference the old child table."""
	cf = frappe.qb.DocType("Custom Field")
	(
		frappe.qb.update(cf)
		.set(cf.options, "Booking Selected Company")
		.where(cf.options == "Venue Selected Company")
		.run()
	)
