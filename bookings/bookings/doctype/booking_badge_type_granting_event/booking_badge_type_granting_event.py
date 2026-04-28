# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class BookingBadgeTypeGrantingEvent(Document):
	"""Virtual child table — rows are populated in-memory by the parent's load_from_db hook.

	No DB persistence: the grid is read-only on the form and reflects the current set of
	Events whose ``grants_badge_type`` points at this Booking Badge Type.
	"""

	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		allow_registrations: DF.Check
		event: DF.Link | None
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		published: DF.Check
		starts_on: DF.Datetime | None
		subject: DF.Data | None
	# end: auto-generated types

	def db_insert(self, *args, **kwargs):
		raise NotImplementedError

	def load_from_db(self):
		raise NotImplementedError

	def db_update(self):
		raise NotImplementedError

	def delete(self):
		raise NotImplementedError

	@staticmethod
	def get_list(filters=None, page_length=20, **kwargs):
		return []
