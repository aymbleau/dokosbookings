# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe.model.document import Document

if TYPE_CHECKING:
	from erpnext.selling.doctype.customer.customer import Customer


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

	def add_to_portal_users(self):
		if self.reference_doctype == "Customer":
			customer: "Customer" = frappe.get_doc("Customer", self.reference_name, for_update=True)  # type: ignore
			if not customer.get("portal_users", {"user": self.user}):
				customer.append("portal_users", {"user": self.user})
				customer.save(ignore_permissions=True)

	def remove_from_portal_users(self):
		if self.reference_doctype == "Customer":
			customer: "Customer" = frappe.get_doc("Customer", self.reference_name, for_update=True)  # type: ignore
			if customer.get("portal_users", {"user": self.user}):
				remaining = customer.get("portal_users", {"user": ("!=", self.user)})
				customer.set("portal_users", remaining)
				customer.save(ignore_permissions=True)
