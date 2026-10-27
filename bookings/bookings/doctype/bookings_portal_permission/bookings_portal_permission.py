# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe.model.document import Document

if TYPE_CHECKING:
	from erpnext.selling.doctype.customer.customer import Customer
	from frappe.contacts.doctype.contact.contact import Contact

# Org rights. A user without a permission doc for an organisation has none of them.
PERMISSION_FIELDS = (
	"p_manage_members",
	"p_read_all_invoices",
	"p_resources_bookings_allowed",
	"p_cancel_org_bookings",
)


class BookingsPortalPermission(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		p_cancel_org_bookings: DF.Check
		p_manage_members: DF.Check
		p_read_all_invoices: DF.Check
		p_resources_bookings_allowed: DF.Check
		reference_doctype: DF.Link
		reference_name: DF.DynamicLink
		user: DF.Link
	# end: auto-generated types

	def after_insert(self):
		self.add_to_portal_users()
		self.link_contact_to_customer()

	def add_to_portal_users(self):
		if self.reference_doctype == "Customer":
			customer: "Customer" = frappe.get_doc("Customer", self.reference_name, for_update=True)  # type: ignore
			if not customer.get("portal_users", {"user": self.user}):
				customer.append("portal_users", {"user": self.user})
				customer.save(ignore_permissions=True)

	def link_contact_to_customer(self):
		if self.reference_doctype != "Customer":
			return

		contact = _get_or_create_contact(self.user)
		if not _has_dynamic_link(contact, "Customer", self.reference_name):
			contact.append("links", {"link_doctype": "Customer", "link_name": self.reference_name})
			contact.save(ignore_permissions=True)

	def remove_from_portal_users(self):
		if self.reference_doctype == "Customer":
			customer: "Customer" = frappe.get_doc("Customer", self.reference_name, for_update=True)  # type: ignore
			if customer.get("portal_users", {"user": self.user}):
				remaining = customer.get("portal_users", {"user": ("!=", self.user)})
				customer.set("portal_users", remaining)
				customer.save(ignore_permissions=True)


def grant_owner_permission(user: str, customer: str) -> BookingsPortalPermission:
	"""Give *user* all org rights on *customer*, unless they already have a permission doc.

	An existing doc is kept as is, so restricted rights are never raised.
	"""
	filters = {"user": user, "reference_doctype": "Customer", "reference_name": customer}
	if name := frappe.db.exists("Bookings Portal Permission", filters):
		return frappe.get_doc("Bookings Portal Permission", name)  # type: ignore

	doc: BookingsPortalPermission = frappe.new_doc("Bookings Portal Permission")  # type: ignore
	doc.update(filters)
	for fieldname in PERMISSION_FIELDS:
		doc.set(fieldname, 1)
	doc.insert(ignore_permissions=True)
	return doc


def _get_or_create_contact(user: str) -> "Contact":
	"""Return the Contact for *user*, creating one if frappe's async create_contact hasn't run yet."""
	from frappe.contacts.doctype.contact.contact import get_contact_name

	# The cart creates contacts with the email only, without the user field.
	contact_name = frappe.db.get_value("Contact", {"user": user}) or get_contact_name(user)
	if contact_name:
		return frappe.get_doc("Contact", contact_name)

	first_name, last_name = frappe.db.get_value("User", user, ["first_name", "last_name"])
	contact: "Contact" = frappe.new_doc("Contact")  # type: ignore
	contact.first_name = first_name or user.split("@")[0]
	contact.last_name = last_name or ""
	contact.user = user
	contact.add_email(user, is_primary=True)
	contact.insert(ignore_permissions=True)
	return contact


def _has_dynamic_link(contact: "Contact", link_doctype: str, link_name: str) -> bool:
	return any(
		link.link_doctype == link_doctype and link.link_name == link_name for link in contact.get("links", [])
	)
