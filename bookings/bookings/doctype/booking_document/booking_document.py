# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from dateutil.rrule import rrulestr
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate
from frappe.utils.user import is_system_user

from bookings.ui.api_handlers.members import bookings_has_org_permission

# Roles allowed to approve or reject. `has_permission` below grants every permission type to the
# document owner and to portal users with organisation rights, so the doctype permission
# alone cannot tell a reviewer from a customer.
REVIEWER_ROLES = ("System Manager",)
REVIEW_FIELDS = ("validation_status", "rejection_reason")


class BookingDocument(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		booking_document_template: DF.Link
		customer: DF.Link | None
		customer_name: DF.Data | None
		document_date: DF.Date
		expiration_date: DF.Date | None
		file: DF.Attach
		rejection_reason: DF.SmallText | None
		status: DF.Literal["Inactive", "Active", "Expired"]
		title: DF.Data | None
		validation_status: DF.Literal["Pending", "Approved", "Rejected"]
	# end: auto-generated types

	def _check_can_review(self):
		user = frappe.session.user
		roles = frappe.get_roles(user)
		if not set(REVIEWER_ROLES) & set(roles):
			frappe.throw(_("Only a reviewer can approve or reject a document"), frappe.PermissionError)

		self.check_permission("write")

		# Nobody reviews their own upload, except a System Manager
		if self.owner == user and "System Manager" not in roles:
			frappe.throw(_("You cannot review your own document"), frappe.PermissionError)

	def _protect_review_fields(self):
		"""The review result changes only through approve() and reject() (they use db_set)."""
		if self.is_new():
			return

		before = self.get_doc_before_save()
		for fieldname in REVIEW_FIELDS:
			self.set(fieldname, before.get(fieldname) if before else None)

	def before_insert(self):
		# A new document always waits for a review
		self.validation_status = "Pending"
		self.rejection_reason = None

	def before_update_after_submit(self):
		self._protect_review_fields()

	def validate(self):
		self._protect_review_fields()
		self.set_title()
		self.set_expiration_date()
		self.set_status()

	@frappe.whitelist()
	def approve(self):
		"""Accept the document. Only managers who can write on it may do it."""
		self._set_validation("Approved")

	@frappe.whitelist()
	def reject(self, reason: str):
		"""Refuse the document. The reason is shown to the customer on the portal."""
		if not (reason or "").strip():
			frappe.throw(_("Please give a reason for the rejection"))
		self._set_validation("Rejected", reason.strip())

	def _set_validation(self, validation_status, reason=None):
		self._check_can_review()
		if self.docstatus != 1:
			frappe.throw(_("Only submitted documents can be approved or rejected"))

		# Validation is independent from the lifecycle: the document stays submitted and
		# the date based status is untouched. Only a rejected document leaves the "valid" set.
		self.db_set({"validation_status": validation_status, "rejection_reason": reason})
		user = frappe.bold(frappe.session.user)
		if reason:
			self.add_comment("Info", _("Document rejected by {0}: {1}").format(user, reason))
		else:
			self.add_comment("Info", _("Document approved by {0}").format(user))

	def set_title(self):
		self.title = f"{self.booking_document_template} - {self.customer}"

	def set_status(self, commit=False):
		status = "Inactive"
		if self.expiration_date and getdate(self.expiration_date) <= getdate(nowdate()):
			status = "Expired"

		elif getdate(self.document_date) <= getdate(nowdate()):
			status = "Active"

		if commit and self.status != status:
			self.db_set("status", status)

		self.status = status

	def set_expiration_date(self):
		# A date given by the user wins: the template's rule is only the default
		if not self.expiration_date:
			self.expiration_date = self.get_expiration_date()
		elif getdate(self.expiration_date) <= getdate(self.document_date):
			frappe.throw(_("The expiration date must be after the document date"))

	def get_expiration_date(self):
		template = frappe.get_cached_doc("Booking Document Template", self.booking_document_template)
		if template.has_expiration_rule and template.rrule:
			if rrule_r := rrulestr(
				template.rrule,
				dtstart=getdate(self.document_date),
				ignoretz=True,
				cache=False,
			):
				for day in list(rrule_r):
					if getdate(day) > getdate(nowdate()):
						return getdate(day)

	def has_permission(self, permtype="read", *, debug=False, user=None):
		if is_system_user(user or frappe.session.user):
			return super().has_permission(permtype, debug=debug, user=user)

		if self.owner == (user or frappe.session.user):
			return True

		if bookings_has_org_permission("p_read_all_invoices"):
			return True

		return False


def set_documents_statuses():
	for document in frappe.get_all(
		"Booking Document", {"docstatus": 1, "status": "Inactive", "document_date": ("<=", nowdate())}
	):
		frappe.get_doc("Booking Document", document.name).set_status(commit=True)

	for document in frappe.get_all(
		"Booking Document", {"docstatus": 1, "status": "Active", "expiration_date": ("<=", nowdate())}
	):
		frappe.get_doc("Booking Document", document.name).set_status(commit=True)
