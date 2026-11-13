# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.docstatus import DocStatus

# Only documents still in use follow the contact: the others keep the address they were made with
OPEN_CONTRACT_STATUSES = ("Draft", "Pending", "Pending Signature", "Active")


@frappe.whitelist()
def get_documents_with_outdated_email(contact: str) -> list[dict]:
	"""Open contracts and subscriptions of the contact whose email is not the contact's own.

	They fetch the contact's email when they are made, and keep it when the contact changes.
	"""
	frappe.has_permission("Contact", "read", contact, throw=True)
	email = frappe.db.get_value("Contact", contact, "email_id")
	if not email:
		return []

	contracts = frappe.get_all(
		"Booking Contract",
		filters={
			"contact_person": contact,
			"docstatus": ("<", DocStatus.cancelled()),
			"status": ("in", OPEN_CONTRACT_STATUSES),
		},
		fields=["name", "email"],
	)
	subscriptions = frappe.get_all(
		"Subscription",
		filters={"contact_person": contact, "status": ("!=", "Cancelled")},
		fields=["name", "contact_email as email"],
	)
	documents = [
		frappe._dict(doctype=doctype, name=document.name, email=document.email)
		for doctype, rows in (("Booking Contract", contracts), ("Subscription", subscriptions))
		for document in rows
		if (document.email or "").strip().lower() != email.strip().lower()
	]
	return [
		document for document in documents if frappe.has_permission(document.doctype, "write", document.name)
	]


@frappe.whitelist(methods=["POST"])
def update_contact_email(contact: str) -> list[dict]:
	"""Copy the contact's email to its open contracts and subscriptions, without an amendment."""
	email = frappe.db.get_value("Contact", contact, "email_id")
	documents = get_documents_with_outdated_email(contact)
	for document in documents:
		if document.doctype == "Booking Contract":
			update_contract_email(document, email)
		else:
			frappe.db.set_value("Subscription", document.name, "contact_email", email)

	return documents


def update_contract_email(document, email):
	contract = frappe.get_doc("Booking Contract", document.name)
	# The email is the contract's signatory: a submitted contract gives them access to the customer
	contract.db_set("email", email)
	if contract.docstatus == DocStatus.submitted():
		contract.link_customer_and_user(email)

	contract.add_comment(
		"Info",
		_("Email changed from {0} to {1} after a change of the contact").format(document.email or "-", email),
	)
