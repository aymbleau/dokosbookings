import frappe

from bookings.ui.utils import ui_get_party


@frappe.whitelist()
def get_document(name):
	try:
		return frappe.get_doc("Booking Document", name)
	except Exception:
		return {}


def get_last_document_for_template(doc):
	template = frappe.get_cached_doc("Booking Document Template", doc["template_title"])
	return template.get_last_document_for(user=frappe.session.user, customer=ui_get_party())


def get_portal_document_status(document) -> str:
	"""Status shown to the customer for the last document of a template.

	The review result comes first: a document that is not approved yet, or was rejected,
	is not usable whatever its dates say. An empty `document` means nothing was uploaded.
	"""
	if not document:
		return "Missing"

	if document.get("validation_status") == "Pending":
		return "Pending Validation"

	if document.get("validation_status") == "Rejected":
		return "Rejected"

	return document.get("status")


@frappe.whitelist()
def create_document(template: str, file_url: str, document_date: str, expiration_date: str | None = None):
	document = frappe.new_doc("Booking Document")
	document.booking_document_template = template
	document.customer = ui_get_party().get("name")
	document.file = file_url
	document.document_date = document_date
	document.expiration_date = expiration_date or None
	document.flags.ignore_permissions = True
	document.insert()
	document.submit()
