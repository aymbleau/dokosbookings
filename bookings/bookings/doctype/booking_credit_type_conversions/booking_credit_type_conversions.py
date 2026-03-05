# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class BookingCreditTypeConversions(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		booking_resource: DF.Link
		credits: DF.Int
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		uom: DF.Link
	# end: auto-generated types

	pass
