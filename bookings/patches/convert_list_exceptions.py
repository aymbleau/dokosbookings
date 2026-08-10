import frappe
from frappe.model.naming import make_autoname
from frappe.query_builder.functions import Max
from frappe.utils import getdate, now

EXCEPTION_DOCTYPE = "Booking Availability Exception"
LIST_TYPES = ("Add (from a list)", "Remove (from a list)")
SOURCE_COLUMNS = ("source_doctype", "source_name", "source_field")


def execute():
	"""Expand 'Add (from a list)' / 'Remove (from a list)' exceptions into individual date rows.

	The "from a list" exception types referenced a source document (e.g. Holiday List)
	and dynamically resolved dates at runtime. Since these types are removed from the
	schema, we expand each referenced document's dates into individual Add/Remove rows.

	This runs before the model sync, when DocTypes in the database may still point to
	modules that no longer exist in the app. Everything is therefore done through the
	database layer: loading a document here would import its controller and fail.
	"""
	if not frappe.db.table_exists(EXCEPTION_DOCTYPE):
		return

	columns = frappe.db.get_table_columns(EXCEPTION_DOCTYPE)
	if not all(column in columns for column in SOURCE_COLUMNS):
		return

	exception = frappe.qb.DocType(EXCEPTION_DOCTYPE)
	rows = (
		frappe.qb.from_(exception)
		.select(
			exception.name,
			exception.parent,
			exception.parenttype,
			exception.parentfield,
			exception.docstatus,
			exception.type,
			exception.source_doctype,
			exception.source_name,
			exception.source_field,
		)
		.where(exception.type.isin(LIST_TYPES))
	).run(as_dict=True)

	if not rows:
		return

	timestamp = now()
	user = frappe.session.user or "Administrator"
	next_idx = {}
	new_rows = []

	for row in rows:
		simple_type = "Add" if row.type.startswith("Add") else "Remove"
		key = (row.parent, row.parenttype, row.parentfield)

		for date in extract_dates(row.source_doctype, row.source_name, row.source_field):
			if key not in next_idx:
				next_idx[key] = get_max_idx(*key) + 1

			new_rows.append(
				(
					make_autoname("hash"),
					row.parent,
					row.parenttype,
					row.parentfield,
					next_idx[key],
					row.docstatus,
					simple_type,
					date,
					user,
					user,
					timestamp,
					timestamp,
				)
			)
			next_idx[key] += 1

	if new_rows:
		frappe.db.bulk_insert(
			EXCEPTION_DOCTYPE,
			fields=[
				"name",
				"parent",
				"parenttype",
				"parentfield",
				"idx",
				"docstatus",
				"type",
				"start_date",
				"owner",
				"modified_by",
				"creation",
				"modified",
			],
			values=new_rows,
		)

	frappe.db.delete(EXCEPTION_DOCTYPE, {"name": ("in", [row.name for row in rows])})
	frappe.db.commit()


def get_max_idx(parent, parenttype, parentfield):
	"""Return the highest idx currently used by a parent's exception rows."""
	exception = frappe.qb.DocType(EXCEPTION_DOCTYPE)
	result = (
		frappe.qb.from_(exception)
		.select(Max(exception.idx))
		.where(
			(exception.parent == parent)
			& (exception.parenttype == parenttype)
			& (exception.parentfield == parentfield)
		)
	).run()

	return (result and result[0][0]) or 0


def extract_dates(source_doctype, source_name, source_field):
	"""Extract dates from a linked document's child table (e.g. Holiday List → holidays)."""
	if not (source_doctype and source_name and source_field):
		return []

	if not (frappe.db.exists("DocType", source_doctype) and frappe.db.table_exists(source_doctype)):
		return []

	if not frappe.db.exists(source_doctype, source_name):
		return []

	field = frappe.get_meta(source_doctype).get_field(source_field)
	if not field or field.fieldtype not in ("Table", "Table MultiSelect") or not field.options:
		return []

	child_doctype = field.options
	if not frappe.db.table_exists(child_doctype):
		return []

	date_fields = frappe.get_meta(child_doctype).get("fields", {"fieldtype": "Date"})
	if not date_fields:
		return []

	dates = frappe.get_all(
		child_doctype,
		filters={
			"parent": source_name,
			"parenttype": source_doctype,
			"parentfield": source_field,
		},
		pluck=date_fields[0].fieldname,
		order_by="idx asc",
		ignore_permissions=True,
	)

	return [getdate(date) for date in dates if date]
