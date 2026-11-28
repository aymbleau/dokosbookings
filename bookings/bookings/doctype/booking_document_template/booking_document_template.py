# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils.nestedset import get_descendants_of
from pypika.functions import Coalesce


class BookingDocumentTemplate(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_document_template_rule.booking_document_template_rule import (
			BookingDocumentTemplateRule,
		)

		conditions: DF.Table[BookingDocumentTemplateRule]
		description: DF.TextEditor | None
		has_expiration_rule: DF.Check
		published: DF.Check
		rrule: DF.SmallText | None
		status: DF.Literal["No Expiration", "Expires Periodically"]
		template_title: DF.Data | None
	# end: auto-generated types

	def validate(self):
		if not self.has_expiration_rule:
			self.rrule = None

		if self.has_expiration_rule:
			if not self.rrule:
				self.has_expiration_rule = False

			self.status = "Expires Periodically"

	def applies_to(self, user, customer=None) -> bool:
		"""Tell if `user` (acting for `customer`) must provide this document.

		No condition means everybody. Otherwise one matching condition is enough.
		"""
		if not self.conditions:
			return True

		return any(_rule_matches(rule, user, customer) for rule in self.conditions)

	def get_last_document_for(self, user, customer=None):
		"""Return the submitted upload of `user` (or `customer`) to show for this template.

		A document without an expiration date comes first, then the one that expires last.
		The newest upload breaks ties. Rejected uploads are kept, so the portal shows the reason.
		"""
		filters = {"booking_document_template": self.name, "docstatus": 1}

		if customer:
			filters["customer"] = customer.name

		elif user:
			filters["owner"] = user

		documents = frappe.get_all(
			"Booking Document",
			filters=filters,
			fields=["name", "expiration_date"],
			order_by="expiration_date desc, creation desc",
		)
		if not documents:
			return {}

		# The database sorts empty dates last; they must come first.
		without_expiration_date = [d for d in documents if not d.expiration_date]
		return frappe.get_doc("Booking Document", (without_expiration_date or documents)[0].name)


def _rule_matches(rule, user, customer) -> bool:
	customer_name = customer.get("name") if customer else None

	if rule.applies_to == "Customer":
		return bool(customer_name) and customer_name == rule.value

	if rule.applies_to == "Customer Group":
		customer_group = customer.get("customer_group") if customer else None
		return bool(customer_group) and customer_group in [
			rule.value,
			*get_descendants_of("Customer Group", rule.value),
		]

	if rule.applies_to == "Role":
		return rule.value in frappe.get_roles(user)

	if rule.applies_to == "Booking Resource":
		party_filters = {"user": user}
		if customer_name:
			party_filters["party_name"] = customer_name
		return bool(
			frappe.get_all(
				"Resource Booking",
				filters={"booking_resource": rule.value, "status": ["!=", "Cancelled"]},
				or_filters=party_filters,
				limit=1,
			)
		)

	return False


def get_applicable_templates(user, customer=None) -> list[str]:
	"""Names of the published templates `user` must provide a document for."""
	return [
		name
		for name in frappe.get_all("Booking Document Template", {"published": 1}, pluck="name")
		if frappe.get_cached_doc("Booking Document Template", name).applies_to(user, customer)
	]
