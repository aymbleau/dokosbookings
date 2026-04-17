# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.model.document import Document

if TYPE_CHECKING:
	from frappe.types import DF


class BookingsGuideEditProposal(Document):
	# begin: auto-generated types
	if TYPE_CHECKING:
		from frappe.types import DF

		creation_guide: DF.Link
		proposed_by: DF.Link
		proposed_content: DF.TextEditor | None
		reviewer_note: DF.SmallText | None
		status: DF.Literal["Pending", "Accepted", "Rejected"]
		target_name: DF.Data | None
		target_type: DF.Literal["", "Stage", "Step", "Supply"]
	# end: auto-generated types

	def before_insert(self) -> None:
		if not self.proposed_by:
			self.proposed_by = frappe.session.user

	def after_insert(self) -> None:
		self._notify_guide_author()

	def _notify_guide_author(self) -> None:
		author = frappe.db.get_value("Bookings Creation Guide", self.creation_guide, "author")
		if not author or author == self.proposed_by:
			return

		guide_title = frappe.db.get_value("Bookings Creation Guide", self.creation_guide, "title")
		notification = frappe.new_doc("Notification Log")
		notification.subject = _("New edit proposal for '{0}'").format(guide_title)
		notification.for_user = author
		notification.from_user = self.proposed_by
		notification.type = "Alert"
		notification.document_type = "Bookings Guide Edit Proposal"
		notification.document_name = self.name
		notification.insert(ignore_permissions=True)
