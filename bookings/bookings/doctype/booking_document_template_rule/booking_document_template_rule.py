# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class BookingDocumentTemplateRule(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		applies_to: DF.Literal["Customer Group", "Customer", "Role", "Booking Resource"]
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		value: DF.DynamicLink
	# end: auto-generated types
