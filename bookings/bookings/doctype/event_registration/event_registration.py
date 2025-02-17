# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

class EventRegistration(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		amount: DF.Currency
		company: DF.Link | None
		contact: DF.Link | None
		customer: DF.Link | None
		email: DF.Data
		event: DF.Link
		first_name: DF.Data
		last_name: DF.Data
		mobile_number: DF.Data | None
		payment_gateway: DF.Link | None
		payment_status: DF.Literal["", "Unpaid", "Pending", "Paid", "Refunded", "To refund", "Failed", "Cancelled"]
		qty: DF.Int
		reference_no: DF.Data | None
		user: DF.Link | None
	# end: auto-generated types

	pass
