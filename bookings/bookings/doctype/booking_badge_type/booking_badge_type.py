# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

class BookingBadgeType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		badge_image: DF.AttachImage | None
		badge_type: DF.Data | None
		disabled: DF.Check
	# end: auto-generated types

	pass
