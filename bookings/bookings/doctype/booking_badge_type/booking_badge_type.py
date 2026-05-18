# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class BookingBadgeType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		badge_image: DF.AttachImage | None
		badge_type: DF.Data | None
		default_validity_days: DF.Int
		disabled: DF.Check
		lms_course: DF.Link | None
	# end: auto-generated types

	def validate(self):
		self.remove_disabled_badges()

	def remove_disabled_badges(self):
		if not self.is_new() and self.disabled:
			frappe.db.delete("Booking Resource Badges", {"badge_type": self.name})
