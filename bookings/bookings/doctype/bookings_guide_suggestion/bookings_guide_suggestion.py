# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

class BookingsGuideSuggestion(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		guide: DF.Link
		status: DF.Literal["Pending", "Approved", "Rejected"]
		suggested_changes: DF.Code | None
		user: DF.Link
	# end: auto-generated types

	pass
