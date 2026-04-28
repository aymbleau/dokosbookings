# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

if TYPE_CHECKING:
	from bookings.bookings.doctype.event_registration.event_registration import EventRegistration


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


def _grant_badge(user: str, badge_type: str, expiration_date: str | None = None) -> str | None:
	"""Submit a Booking Badge for ``user`` of ``badge_type`` if they don't already hold it.

	Returns the new badge name, or ``None`` if the user already has an active badge of this type.
	"""
	if not (user and badge_type):
		return None

	existing = frappe.db.exists("Booking Badge", {
		"user": user,
		"badge_type": badge_type,
		"status": "Active",
		"docstatus": 1,
	})
	if existing:
		return None

	badge = frappe.new_doc("Booking Badge")
	badge.user = user
	badge.badge_type = badge_type
	if expiration_date:
		badge.expiration_date = getdate(expiration_date)
	badge.flags.ignore_permissions = True
	badge.insert()
	badge.submit()
	return badge.name


def grant_badge_from_lms_certificate(doc, method=None):
	"""Auto-grant a Booking Badge when an LMS Certificate is issued.

	Triggered by the ``LMS Certificate`` ``after_insert`` doc event. The certificate is
	only issued by Frappe LMS once the student has passed the course evaluation, so its
	creation is a sufficient signal of "completion with passing grade".

	No-op when the certificate's course is not linked to any Booking Badge Type.
	"""
	user = doc.get("member")
	course = doc.get("course")
	if not (user and course):
		return

	badge_type = frappe.db.get_value("Booking Badge Type", {
		"lms_course": course,
		"disabled": 0,
	}, "name")
	if not badge_type:
		return

	_grant_badge(user, badge_type, expiration_date=doc.get("expiry_date"))


def grant_badge_from_event_attendance(doc: "EventRegistration", method=None) -> str | None:
	"""Auto-grant a Booking Badge when a registrant is marked as attended.

	Triggered by the ``Event Registration`` ``on_update`` doc event (as a backstop) and
	by the explicit ``mark_attended`` whitelisted method. Only acts on submitted
	registrations with ``attended=1``, and on the 0→1 transition when invoked via the hook.

	Returns the granted Booking Badge name, or ``None`` when no badge is granted.
	"""
	if not doc.get("attended"):
		return None
	if not doc.get("user") or doc.docstatus != 1:
		return None

	previous = doc.get_doc_before_save()
	if previous and previous.get("attended"):
		return None

	badge_type = frappe.db.get_value("Event", doc.event, "grants_badge_type")
	if not badge_type:
		return None

	return _grant_badge(doc.user, badge_type)


@frappe.whitelist()
def get_badge_grant_routes(badge_type: str) -> dict:
	"""Return the available routes a user can take to obtain ``badge_type``.

	Used by the booking page to tell users *how* to get a missing badge — either by
	completing a linked LMS course, or by attending an upcoming training event.
	"""
	from frappe.utils import now_datetime

	routes: dict = {"badge_type": badge_type, "lms_course": None, "upcoming_events": []}

	type_doc = frappe.db.get_value(
		"Booking Badge Type", badge_type, ["lms_course", "disabled"], as_dict=True
	)
	if not type_doc or type_doc.disabled:
		return routes

	if type_doc.lms_course and frappe.db.exists("DocType", "LMS Course"):
		course = frappe.db.get_value(
			"LMS Course", type_doc.lms_course, ["name", "title"], as_dict=True
		)
		if course:
			routes["lms_course"] = {
				"name": course.name,
				"title": course.title or course.name,
				"url": f"/lms/courses/{course.name}",
			}

	if frappe.db.has_column("Event", "grants_badge_type"):
		routes["upcoming_events"] = frappe.get_all(
			"Event",
			filters={
				"grants_badge_type": badge_type,
				"starts_on": (">=", now_datetime()),
				"published": 1,
				"allow_registrations": 1,
			},
			fields=["name", "subject", "starts_on", "route"],
			order_by="starts_on asc",
			limit=5,
		)

	return routes
