# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

class BookingBadge(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		badge_type: DF.Link
		expiration_date: DF.Date | None
		naming_series: DF.Literal[".{user}.-.{badge_type}.-.####"]
		user: DF.Link
	# end: auto-generated types

	pass
