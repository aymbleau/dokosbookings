import frappe


def execute():
	"""Convert 'Add (from a list)' / 'Remove (from a list)' exceptions to simple Add/Remove.

	The "from a list" exception types have been removed from the schema.
	Any existing rows referencing them are converted to their simple counterparts
	so the exception engine continues to process them correctly.
	"""
	frappe.db.sql("""
		UPDATE `tabBooking Availability Exception`
		SET type = 'Add'
		WHERE type = 'Add (from a list)'
	""")
	frappe.db.sql("""
		UPDATE `tabBooking Availability Exception`
		SET type = 'Remove'
		WHERE type = 'Remove (from a list)'
	""")
