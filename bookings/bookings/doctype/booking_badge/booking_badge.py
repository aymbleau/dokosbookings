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

	def before_insert(self):
		"""Apply the badge type's default validity when no explicit expiration is set.

		This runs for every creation path — auto-grant via ``_grant_badge``, manual desk
		entry, or direct API ``insert``. The caller can still pass an explicit
		``expiration_date`` to override.
		"""
		from frappe.utils import add_days

		if self.expiration_date or not self.badge_type:
			return
		validity = frappe.db.get_value(
			"Booking Badge Type", self.badge_type, "default_validity_days"
		) or 0
		if validity > 0:
			self.expiration_date = add_days(nowdate(), validity)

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

	Renewal semantics: only ``Active`` badges block a re-grant. If the user previously held
	an ``Expired`` or ``Cancelled`` badge of the same type, a fresh ``Active`` row is issued
	and the old one is preserved as history.

	Expiration: caller may pass an explicit ``expiration_date``; otherwise the badge type's
	``default_validity_days`` is applied by ``BookingBadge.before_insert``.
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
	return get_badge_grant_routes_bulk([badge_type]).get(badge_type) or {
		"badge_type": badge_type,
		"lms_course": None,
		"upcoming_events": [],
	}


def get_badge_grant_routes_bulk(badge_types: list[str]) -> dict[str, dict]:
	"""Batched variant of :func:`get_badge_grant_routes` for N badges in 3 queries total.

	Resource pages and missing-badge error messages typically reference several badges at
	once; calling the per-badge function in a loop produces N×3 queries. This consolidates
	to: one Booking Badge Type fetch, one LMS Course fetch, one Event fetch.
	"""
	from frappe.utils import now_datetime

	out: dict[str, dict] = {
		bt: {"badge_type": bt, "lms_course": None, "upcoming_events": []} for bt in badge_types
	}
	if not badge_types:
		return out

	type_rows = frappe.get_all(
		"Booking Badge Type",
		filters={"name": ("in", badge_types), "disabled": 0},
		fields=["name", "lms_course"],
	)
	active_types = {row.name: row for row in type_rows}
	if not active_types:
		return out

	course_ids = [row.lms_course for row in type_rows if row.lms_course]
	courses_by_id: dict[str, dict] = {}
	if course_ids and frappe.db.exists("DocType", "LMS Course"):
		for course in frappe.get_all(
			"LMS Course",
			filters={"name": ("in", course_ids)},
			fields=["name", "title"],
		):
			courses_by_id[course.name] = {
				"name": course.name,
				"title": course.title or course.name,
				"url": f"/lms/courses/{course.name}",
			}

	events_by_badge: dict[str, list[dict]] = {bt: [] for bt in active_types}
	if frappe.db.has_column("Event", "grants_badge_type"):
		# One query, then bucket by badge type. The 5-per-badge cap is preserved per badge.
		for event in frappe.get_all(
			"Event",
			filters={
				"grants_badge_type": ("in", list(active_types)),
				"starts_on": (">=", now_datetime()),
				"published": 1,
				"allow_registrations": 1,
			},
			fields=["name", "subject", "starts_on", "route", "grants_badge_type"],
			order_by="starts_on asc",
		):
			bucket = events_by_badge.setdefault(event.grants_badge_type, [])
			if len(bucket) < 5:
				bucket.append(
					{"name": event.name, "subject": event.subject, "starts_on": event.starts_on, "route": event.route}
				)

	for bt, type_row in active_types.items():
		entry = out[bt]
		if type_row.lms_course and (course := courses_by_id.get(type_row.lms_course)):
			entry["lms_course"] = course
		entry["upcoming_events"] = events_by_badge.get(bt, [])

	return out
