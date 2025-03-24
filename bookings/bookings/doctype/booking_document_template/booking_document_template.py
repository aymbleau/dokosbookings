# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from pypika import Order
from pypika.functions import Coalesce


class BookingDocumentTemplate(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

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

	def get_last_document_for(self, user, customer=None):
		booking_document = frappe.qb.DocType("Booking Document")

		query = (
			frappe.qb.from_(booking_document)
			.select(booking_document.name, booking_document.document_date, booking_document.expiration_date)
			.where(booking_document.booking_document_template == self.name)
			.where(booking_document.docstatus == 1)
			.orderby(booking_document.expiration_date, order=Order.desc)
		)

		if customer:
			query = query.where(booking_document.customer == customer.name)

		elif user:
			query = query.where(booking_document.owner == user)

		if documents := query.run(as_dict=True):
			if documents_without_expiration_date := [d for d in documents if not d["expiration_date"]]:
				return frappe.get_doc("Booking Document", documents_without_expiration_date[0].name)

			return frappe.get_doc("Booking Document", documents[0].name)

		return {}
