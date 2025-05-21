# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

class BookingPortalLinks(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		icon: DF.Data
		label: DF.Data
		limit_to_role: DF.Link | None
		open_in_a_new_tab: DF.Check
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		url: DF.SmallText
	# end: auto-generated types

	pass
