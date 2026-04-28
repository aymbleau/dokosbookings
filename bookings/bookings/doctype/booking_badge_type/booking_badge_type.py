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

		from bookings.bookings.doctype.booking_badge_type_granting_event.booking_badge_type_granting_event import (
			BookingBadgeTypeGrantingEvent,
		)

		badge_image: DF.AttachImage | None
		badge_type: DF.Data | None
		default_validity_days: DF.Int
		disabled: DF.Check
		granting_events: DF.Table[BookingBadgeTypeGrantingEvent]
		lms_course: DF.Link | None
	# end: auto-generated types

	def load_from_db(self):
		super().load_from_db()
		self._populate_granting_events()

	def _populate_granting_events(self):
		"""Fill the virtual ``granting_events`` table with Events that grant this badge.

		Capped at 100 rows; the grid paginates client-side. Recurring training series
		can produce dozens of occurrences — admins beyond the cap can use the standard
		Event list filtered by ``grants_badge_type``.
		"""
		self.set("granting_events", [])
		if not frappe.db.has_column("Event", "grants_badge_type"):
			return
		rows = frappe.get_all(
			"Event",
			filters={"grants_badge_type": self.name},
			fields=["name as event", "subject", "starts_on", "published", "allow_registrations"],
			order_by="starts_on asc",
			limit=100,
		)
		for row in rows:
			self.append("granting_events", row)

	def validate(self):
		self.remove_disabled_badges()

	def remove_disabled_badges(self):
		if not self.is_new() and self.disabled:
			resources = frappe.get_all("Booking Resource Badges", filters={"badge_type": self.name}, pluck="name")
			for resource in resources:
				frappe.delete_doc("Booking Resource Badges", resource)
