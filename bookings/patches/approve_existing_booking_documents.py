import frappe


def execute():
	"""Documents submitted before the validation workflow existed were accepted as is."""
	frappe.db.set_value(
		"Booking Document",
		{"docstatus": 1, "validation_status": "Pending"},
		"validation_status",
		"Approved",
		update_modified=False,
	)
