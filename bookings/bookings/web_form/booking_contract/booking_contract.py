import frappe
from frappe import _
from frappe.utils import global_date_format

from bookings.ui.utils import get_print_url


def get_context(context):
	doc = frappe.get_cached_doc("Booking Contract", frappe.form_dict.name)
	if doc.signatory:
		context.allow_edit = False
		context.in_view_mode = True
		context.termination_date = global_date_format(doc.get_termination_date())

	context.contract_status = doc.status
	context.print_url = get_print_url(doc.doctype, doc)


@frappe.whitelist()
def terminate_contract(contract):
	doc = frappe.get_doc("Booking Contract", contract)
	termination_date = doc.get_termination_date()
	doc.terminate_contract(termination_date)

	return termination_date
