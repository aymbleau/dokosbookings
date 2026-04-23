import frappe
from frappe.utils import getdate


def execute():
	"""Expand 'Add (from a list)' / 'Remove (from a list)' exceptions into individual date rows.

	The "from a list" exception types referenced a source document (e.g. Holiday List)
	and dynamically resolved dates at runtime. Since these types are removed from the
	schema, we expand each referenced document's dates into individual Add/Remove rows.
	"""
	availabilities = frappe.get_all(
		"Booking Availability Exception",
		filters={"type": ["in", ["Add (from a list)", "Remove (from a list)"]]},
		fields=["parent"],
		group_by="parent",
		pluck="parent",
	)

	if not availabilities:
		return

	for avail_name in availabilities:
		avail = frappe.get_doc("Booking Availability", avail_name)
		to_remove = []

		for exc in avail.exceptions:
			if exc.type not in ("Add (from a list)", "Remove (from a list)"):
				continue

			simple_type = "Add" if exc.type.startswith("Add") else "Remove"
			dates = extract_dates(exc.source_doctype, exc.source_name, exc.source_field)

			for date in dates:
				avail.append("exceptions", {
					"type": simple_type,
					"start_date": date,
				})

			to_remove.append(exc)

		for exc in to_remove:
			avail.remove(exc)

		avail.flags.ignore_validate = True
		avail.flags.ignore_mandatory = True
		avail.save()

	frappe.db.commit()


def extract_dates(source_doctype, source_name, source_field):
	"""Extract dates from a linked document's child table (e.g. Holiday List → holidays)."""
	if not (source_doctype and source_name and source_field):
		return []

	try:
		doc = frappe.get_doc(source_doctype, source_name)
	except frappe.DoesNotExistError:
		return []

	source = doc.get(source_field)
	if not source:
		return []

	date_fields = source[0].meta.get("fields", {"fieldtype": "Date"})
	if not date_fields:
		return []

	date_fieldname = date_fields[0].fieldname
	return [getdate(row.get(date_fieldname)) for row in source if row.get(date_fieldname)]
