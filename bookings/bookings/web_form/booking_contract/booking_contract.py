import frappe
from frappe import _

def get_context(context):
	if frappe.db.get_value("Booking Contract", frappe.form_dict.name, "docstatus") > 0:
		context.allow_edit = False
		context.in_view_mode = True
