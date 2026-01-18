# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate


class BookingBadge(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		badge_type: DF.Link
		expiration_date: DF.Date | None
		naming_series: DF.Literal[".{user}.-.{badge_type}.-.####"]
		status: DF.Literal["Draft", "Active", "Expired", "Cancelled"]
		user: DF.Link
	# end: auto-generated types

	def on_cancel(self):
		self.status = "Cancelled"

	def before_submit(self):
		if self.has_this_badge():
			frappe.throw(_("This user is already linked to a valid version of this badge."))

		if self.expiration_date and self.expiration_date < nowdate():
			self.status = "Expired"
		else:
			self.status = "Active"

	def has_this_badge(self):
		return frappe.db.exists("Booking Badge", {
			"user": self.user,
			"badge_type": self.badge_type,
			"name": ("!=", self.name),
			"status": "Active",
			"docstatus": 1
		})


def set_status_for_badges():
	from frappe.query_builder.functions import IfNull
	BB = frappe.qb.DocType("Booking Badge")

	for badge in frappe.get_all("Booking Badge", filters={
		"status": ("!=", "Expired"),
		"docstatus": 1,
		IfNull(BB.expiration_date, "9999-12-31"): ("<", nowdate())
	}, pluck="name"):
		frappe.db.set_value("Booking Badge", badge, "status", "Expired")


def get_user_badges(user):
	return frappe.get_all("Booking Badge", filters={
		"user": user,
		"status": "Active",
		"docstatus": 1
	}, pluck="badge_type", distinct=True)
