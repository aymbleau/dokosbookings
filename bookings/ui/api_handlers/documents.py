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
