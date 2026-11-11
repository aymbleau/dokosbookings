import frappe
from frappe import _
from frappe.utils import format_date, getdate, global_date_format

from bookings.ui.api_handlers.list import get_list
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
def terminate_contract(contract: str, at_date: str | None = None):
	doc = frappe.get_doc("Booking Contract", contract)
	if not can_terminate(doc):
		frappe.throw(_("You are not permitted to terminate this contract"), frappe.PermissionError)

	min_termination_date = doc.get_minimum_termination_date()

	termination_date = min_termination_date
	if at_date:
		at_date = getdate(at_date)
		if at_date >= min_termination_date:
			termination_date = at_date

	doc.terminate_contract(termination_date.isoformat())
	doc.add_comment(
		"Info",
		_("Terminated by the customer from the portal, ends on {0}").format(format_date(termination_date)),
	)

	return termination_date


def can_terminate(doc) -> bool:
	"""The contract's signatory, or a portal user who sees it in the customer's contract list."""
	if frappe.has_permission(doc.doctype, "write", doc):
		return True

	if doc.has_webform_permission():
		return True

	return bool(get_list(doc.doctype, filters={"name": doc.name}))
