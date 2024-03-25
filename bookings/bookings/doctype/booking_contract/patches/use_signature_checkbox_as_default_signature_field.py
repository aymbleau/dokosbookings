
import frappe
def execute():
	"""Use signature checkbox as default signature field"""
	# Write your patch here.
	for contract in frappe.get_all("Booking Contract", filters={"signature": ("is set", 1)}):
		frappe.db.set_value("Booking Contract", contract.name, "signature_checkbox", 1)
