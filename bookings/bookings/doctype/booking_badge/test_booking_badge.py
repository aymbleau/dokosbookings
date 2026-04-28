# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

from types import SimpleNamespace

import frappe
from bookings.tests.utils import BookingsTestSuite
from frappe.utils import add_days, add_to_date, nowdate

from bookings.bookings.doctype.booking_badge.booking_badge import (
	_grant_badge,
	get_badge_grant_routes,
	get_user_badges,
	grant_badge_from_event_attendance,
	grant_badge_from_lms_certificate,
	set_status_for_badges,
)
from bookings.ui.api_handlers.book import check_badges


class TestBookingBadge(BookingsTestSuite):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.created_badge_types = []

	@classmethod
	def tearDownClass(cls):
		for bt in cls.created_badge_types:
			if frappe.db.exists("Booking Badge Type", bt):
				frappe.delete_doc("Booking Badge Type", bt, force=True)
		frappe.db.commit()
		super().tearDownClass()

	def _fresh_badge_type(self):
		name = f"_Test Badge {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": name,
			}
		).insert(ignore_permissions=True)
		self.created_badge_types.append(name)
		return name

	def _create_badge(self, user="Administrator", badge_type=None, expiration_date=None):
		if badge_type is None:
			badge_type = self._fresh_badge_type()
		badge = frappe.get_doc(
			{
				"doctype": "Booking Badge",
				"user": user,
				"badge_type": badge_type,
				"expiration_date": expiration_date,
			}
		)
		badge.insert(ignore_permissions=True)
		return badge

	def test_badge_active_on_submit(self):
		badge = self._create_badge()
		badge.submit()

		self.assertEqual(badge.status, "Active")

	def test_badge_cancelled_on_cancel(self):
		badge = self._create_badge()
		badge.submit()
		badge.cancel()

		self.assertEqual(badge.status, "Cancelled")

	def test_duplicate_active_badge_blocked(self):
		bt = self._fresh_badge_type()
		badge1 = self._create_badge(badge_type=bt)
		badge1.submit()

		badge2 = self._create_badge(badge_type=bt)
		with self.assertRaises(frappe.ValidationError):
			badge2.submit()

	def test_badge_expired_immediately_if_past_date(self):
		badge = self._create_badge(expiration_date=add_days(nowdate(), -1))
		badge.submit()

		self.assertEqual(badge.status, "Expired")

	def test_badge_expiry_scheduler(self):
		badge = self._create_badge(expiration_date=add_days(nowdate(), -1))
		badge.submit()
		# Badge with past expiration is set to Expired on submit,
		# so reset to Active to test the scheduler path
		frappe.db.set_value("Booking Badge", badge.name, "status", "Active")

		set_status_for_badges()

		badge.reload()
		self.assertEqual(badge.status, "Expired")

	def test_default_validity_days_applied_when_no_expiration_passed(self):
		"""``_grant_badge`` falls back to the type's default validity if no expiration is passed."""
		bt = self._fresh_badge_type()
		frappe.db.set_value("Booking Badge Type", bt, "default_validity_days", 30)

		name = _grant_badge("Administrator", bt)
		self.assertIsNotNone(name)
		expiry = frappe.db.get_value("Booking Badge", name, "expiration_date")
		self.assertEqual(str(expiry), add_days(nowdate(), 30))

	def test_explicit_expiration_overrides_default_validity(self):
		bt = self._fresh_badge_type()
		frappe.db.set_value("Booking Badge Type", bt, "default_validity_days", 30)
		explicit = add_days(nowdate(), 7)

		name = _grant_badge("Administrator", bt, expiration_date=explicit)
		self.assertIsNotNone(name)
		expiry = frappe.db.get_value("Booking Badge", name, "expiration_date")
		self.assertEqual(str(expiry), explicit)

	def test_no_default_validity_means_no_expiration(self):
		bt = self._fresh_badge_type()
		# default_validity_days left at 0 / unset
		name = _grant_badge("Administrator", bt)
		self.assertIsNotNone(name)
		expiry = frappe.db.get_value("Booking Badge", name, "expiration_date")
		self.assertIsNone(expiry)

	def test_default_validity_applied_on_direct_insert(self):
		"""Default validity applies to badges created directly (not just auto-granted)."""
		bt = self._fresh_badge_type()
		frappe.db.set_value("Booking Badge Type", bt, "default_validity_days", 14)

		badge = frappe.get_doc(
			{"doctype": "Booking Badge", "user": "Administrator", "badge_type": bt}
		).insert(ignore_permissions=True)
		self.assertEqual(str(badge.expiration_date), add_days(nowdate(), 14))

	def test_get_user_badges_returns_active_only(self):
		active_type = self._fresh_badge_type()
		expired_type = self._fresh_badge_type()

		active = self._create_badge(badge_type=active_type)
		active.submit()

		expired = self._create_badge(
			badge_type=expired_type,
			expiration_date=add_days(nowdate(), -1),
		)
		expired.submit()

		badges = get_user_badges("Administrator")
		self.assertIn(active_type, badges)
		self.assertNotIn(expired_type, badges)


TEST_USER = "test@example.com"


class TestBadgeEnforcement(BookingsTestSuite):
	"""Badge requirements on a Booking Resource block unbadged users from booking."""

	def setUp(self):
		super().setUp()

		self.badge_type_name = f"_Test Badge Enforcement {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": self.badge_type_name,
			}
		).insert(ignore_permissions=True)

		item_group = frappe.db.get_all(
			"Item Group",
			filters={"parent_item_group": ["in", ["", None]]},
			limit=1,
			pluck="name",
		)[0]

		gated_item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_Test Gated Item {frappe.generate_hash(length=6)}",
				"item_group": item_group,
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)

		self.resource = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": gated_item.name,
				"label": gated_item.item_code,
				"item_group": item_group,
				"badges": [{"badge_type": self.badge_type_name}],
			}
		).insert(ignore_permissions=True)

		open_item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_Test Open Item {frappe.generate_hash(length=6)}",
				"item_group": item_group,
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)

		self.open_resource = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": open_item.name,
				"label": open_item.item_code,
				"item_group": item_group,
			}
		).insert(ignore_permissions=True)

	def tearDown(self):
		for resource in (self.open_resource, self.resource):
			frappe.delete_doc("Booking Resource", resource.name, force=True)
		super().tearDown()

	def _act_as_test_user(self):
		frappe.set_user(TEST_USER)
		self.addCleanup(frappe.set_user, "Administrator")

	def _submit_badge(self, **kwargs):
		"""Create, submit, and register cleanup for a Booking Badge."""
		badge = frappe.get_doc({"doctype": "Booking Badge", **kwargs})
		badge.insert(ignore_permissions=True)
		badge.submit()
		return badge

	def test_blocked_without_badge(self):
		"""User without the required badge cannot book."""
		self._act_as_test_user()

		with self.assertRaises(frappe.ValidationError):
			check_badges(self.resource.website_item)

	def test_blocked_with_expired_badge(self):
		"""Expired badge does not satisfy the requirement."""
		badge = self._submit_badge(
			user=TEST_USER,
			badge_type=self.badge_type_name,
			expiration_date=add_days(nowdate(), -1),
		)
		self.assertEqual(badge.status, "Expired")

		self._act_as_test_user()

		with self.assertRaises(frappe.ValidationError):
			check_badges(self.resource.website_item)

	def test_allowed_with_active_badge(self):
		"""Active submitted badge satisfies the requirement."""
		badge = self._submit_badge(
			user=TEST_USER,
			badge_type=self.badge_type_name,
		)
		self.assertEqual(badge.status, "Active")

		self._act_as_test_user()

		check_badges(self.resource.website_item)

	def test_no_enforcement_without_requirement(self):
		"""Resource with no badge requirements allows any user."""
		self._act_as_test_user()

		check_badges(self.open_resource.website_item)

	def test_missing_badge_message_lists_upcoming_event(self):
		"""When a badge is missing, the error mentions the upcoming training event."""
		grant_event = _create_event(
			subject="_Test Safety Training",
			grants_badge_type=self.badge_type_name,
			starts_on=add_to_date(nowdate(), days=2),
		)
		try:
			self._act_as_test_user()

			with self.assertRaises(frappe.ValidationError) as cm:
				check_badges(self.resource.website_item)

			self.assertIn("_Test Safety Training", str(cm.exception))
		finally:
			frappe.set_user("Administrator")
			frappe.delete_doc("Event", grant_event.name, force=True, ignore_permissions=True)


def _create_event(subject: str, grants_badge_type: str, starts_on=None):
	doc = frappe.get_doc(
		{
			"doctype": "Event",
			"subject": subject,
			"event_type": "Public",
			"starts_on": starts_on or add_to_date(nowdate(), days=1),
			"published": 1,
			"allow_registrations": 1,
			"grants_badge_type": grants_badge_type,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc


class TestLMSCertificateGrant(BookingsTestSuite):
	"""LMS Certificate creation auto-grants the linked Booking Badge Type."""

	def setUp(self):
		super().setUp()
		self.user = "test@example.com"
		self.badge_type_name = f"_Test LMS Badge {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": self.badge_type_name,
			}
		).insert(ignore_permissions=True)
		# Bypass Link validation: tests cover the case where LMS isn't installed too.
		frappe.db.set_value(
			"Booking Badge Type", self.badge_type_name, "lms_course", "fake-course-1"
		)
		self.addCleanup(self._cleanup)

	def _cleanup(self):
		# Clean up any badges we granted during the test
		for name in frappe.get_all(
			"Booking Badge", filters={"badge_type": self.badge_type_name}, pluck="name"
		):
			doc = frappe.get_doc("Booking Badge", name)
			if doc.docstatus == 1:
				doc.cancel()
			frappe.delete_doc("Booking Badge", name, force=True, ignore_permissions=True)
		frappe.delete_doc("Booking Badge Type", self.badge_type_name, force=True, ignore_permissions=True)

	def _fake_certificate(self, course="fake-course-1", expiry_date=None):
		# We don't install Frappe LMS in tests — fake the relevant fields.
		return SimpleNamespace(
			get=lambda key: {"member": self.user, "course": course, "expiry_date": expiry_date}.get(key)
		)

	def test_certificate_grants_badge(self):
		grant_badge_from_lms_certificate(self._fake_certificate())

		badges = get_user_badges(self.user)
		self.assertIn(self.badge_type_name, badges)

	def test_certificate_for_unrelated_course_is_noop(self):
		grant_badge_from_lms_certificate(self._fake_certificate(course="some-other-course"))

		self.assertNotIn(self.badge_type_name, get_user_badges(self.user))

	def test_certificate_does_not_duplicate_existing_badge(self):
		grant_badge_from_lms_certificate(self._fake_certificate())
		# Re-issue: should not create a second badge
		grant_badge_from_lms_certificate(self._fake_certificate())

		count = frappe.db.count(
			"Booking Badge",
			{"user": self.user, "badge_type": self.badge_type_name, "docstatus": 1},
		)
		self.assertEqual(count, 1)

	def test_certificate_carries_expiry_date(self):
		expiry = add_days(nowdate(), 30)
		grant_badge_from_lms_certificate(self._fake_certificate(expiry_date=expiry))

		badge_name = frappe.db.get_value(
			"Booking Badge",
			{"user": self.user, "badge_type": self.badge_type_name, "docstatus": 1},
			"name",
		)
		self.assertEqual(
			str(frappe.db.get_value("Booking Badge", badge_name, "expiration_date")), expiry
		)


class TestEventAttendanceGrant(BookingsTestSuite):
	"""Marking a registrant as attended on a training event auto-grants the badge."""

	def setUp(self):
		super().setUp()
		self.user = "test@example.com"
		self.badge_type_name = f"_Test Event Badge {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": self.badge_type_name,
			}
		).insert(ignore_permissions=True)
		self.event = _create_event(
			subject=f"_Test Training {frappe.generate_hash(length=6)}",
			grants_badge_type=self.badge_type_name,
		)
		self.addCleanup(self._cleanup)

	def _cleanup(self):
		# Cancel/delete registrations referencing this event
		for name in frappe.get_all(
			"Event Registration", filters={"event": self.event.name}, pluck="name"
		):
			doc = frappe.get_doc("Event Registration", name)
			if doc.docstatus == 1:
				doc.flags.ignore_permissions = True
				doc.cancel()
			frappe.delete_doc(
				"Event Registration", name, force=True, ignore_permissions=True
			)
		for name in frappe.get_all(
			"Booking Badge", filters={"badge_type": self.badge_type_name}, pluck="name"
		):
			doc = frappe.get_doc("Booking Badge", name)
			if doc.docstatus == 1:
				doc.cancel()
			frappe.delete_doc("Booking Badge", name, force=True, ignore_permissions=True)
		frappe.delete_doc("Event", self.event.name, force=True, ignore_permissions=True)
		frappe.delete_doc(
			"Booking Badge Type", self.badge_type_name, force=True, ignore_permissions=True
		)

	def _create_registration(self):
		reg = frappe.get_doc(
			{
				"doctype": "Event Registration",
				"event": self.event.name,
				"user": self.user,
				"first_name": "Test",
				"last_name": "User",
				"email": self.user,
			}
		)
		reg.flags.ignore_permissions = True
		reg.insert()
		reg.submit()
		return reg

	def test_attendance_grants_badge(self):
		reg = self._create_registration()
		reg.db_set("attended", 1)
		reg.reload()
		grant_badge_from_event_attendance(reg)

		self.assertIn(self.badge_type_name, get_user_badges(self.user))

	def test_unattended_registration_does_not_grant(self):
		reg = self._create_registration()
		grant_badge_from_event_attendance(reg)

		self.assertNotIn(self.badge_type_name, get_user_badges(self.user))

	def test_event_without_grant_field_is_noop(self):
		reg = self._create_registration()
		# Clear the grant field on the event
		frappe.db.set_value("Event", self.event.name, "grants_badge_type", None)
		reg.db_set("attended", 1)
		reg.reload()
		grant_badge_from_event_attendance(reg)

		self.assertNotIn(self.badge_type_name, get_user_badges(self.user))


class TestBadgeGrantRoutes(BookingsTestSuite):
	"""``get_badge_grant_routes`` returns LMS course + upcoming events for a badge."""

	def setUp(self):
		super().setUp()
		self.badge_type_name = f"_Test Routes {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": self.badge_type_name,
			}
		).insert(ignore_permissions=True)
		self.events = []
		self.addCleanup(self._cleanup)

	def _cleanup(self):
		for ev in self.events:
			frappe.delete_doc("Event", ev, force=True, ignore_permissions=True)
		frappe.delete_doc(
			"Booking Badge Type", self.badge_type_name, force=True, ignore_permissions=True
		)

	def test_returns_upcoming_event(self):
		ev = _create_event(
			subject="_Test Upcoming",
			grants_badge_type=self.badge_type_name,
			starts_on=add_to_date(nowdate(), days=3),
		)
		self.events.append(ev.name)

		routes = get_badge_grant_routes(self.badge_type_name)
		event_names = [e["name"] for e in routes["upcoming_events"]]
		self.assertIn(ev.name, event_names)

	def test_excludes_past_events(self):
		ev = _create_event(
			subject="_Test Past",
			grants_badge_type=self.badge_type_name,
			starts_on=add_to_date(nowdate(), days=-3),
		)
		self.events.append(ev.name)

		routes = get_badge_grant_routes(self.badge_type_name)
		event_names = [e["name"] for e in routes["upcoming_events"]]
		self.assertNotIn(ev.name, event_names)

	def test_disabled_badge_returns_empty_routes(self):
		frappe.db.set_value("Booking Badge Type", self.badge_type_name, "disabled", 1)

		routes = get_badge_grant_routes(self.badge_type_name)
		self.assertIsNone(routes["lms_course"])
		self.assertEqual(routes["upcoming_events"], [])


class TestMissingBadgeMessageEscaping(BookingsTestSuite):
	"""``_format_missing_badges_message`` escapes hostile values as defense-in-depth.

	Frappe sanitises Event.subject and similar fields itself, but the formatter must
	not rely on upstream sanitisation — LMS course titles, custom Event fields, and
	migrated data may all carry unescaped HTML.
	"""

	def test_hostile_inputs_are_escaped(self):
		from unittest.mock import patch

		from bookings.ui.api_handlers.book import _format_missing_badges_message

		hostile_routes = {
			"badge_type": "Welder",
			"lms_course": {
				"name": "course-1",
				"title": '<img src=x onerror="alert(1)">',
				"url": '/lms/courses/"><script>alert(2)</script>',
			},
			"upcoming_events": [
				{
					"name": "EV00001",
					"subject": '<script>alert("xss")</script>',
					"route": 'events/"><script>alert(3)</script>',
				}
			],
		}

		with patch(
			"bookings.ui.api_handlers.book.get_badge_grant_routes",
			return_value=hostile_routes,
		):
			msg = _format_missing_badges_message(["Welder"])

		self.assertNotIn("<script>", msg)
		self.assertNotIn("<img", msg)
		self.assertNotIn('onerror="', msg)
		self.assertIn("&lt;script&gt;", msg)
		self.assertIn("&lt;img", msg)


class TestBulkAttendanceAtomicity(BookingsTestSuite):
	"""``bulk_mark_attended`` must reject the whole batch when any event is in the future.

	Half-applied state would silently grant some badges and leave other registrations
	unmarked — an admin nightmare. Pre-validation refuses upfront.
	"""

	def setUp(self):
		super().setUp()
		self.user = "test@example.com"
		self.badge_type = f"_Test Bulk {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{"doctype": "Booking Badge Type", "badge_type": self.badge_type}
		).insert(ignore_permissions=True)

		# Past event (started yesterday) and a future one
		self.past_event = _create_event(
			subject="_Past Training",
			grants_badge_type=self.badge_type,
			starts_on=add_to_date(nowdate(), days=-1),
		)
		self.future_event = _create_event(
			subject="_Future Training",
			grants_badge_type=self.badge_type,
			starts_on=add_to_date(nowdate(), days=7),
		)
		self.past_reg = self._register(self.past_event.name)
		self.future_reg = self._register(self.future_event.name)
		self.addCleanup(self._cleanup)

	def _register(self, event_name: str) -> str:
		reg = frappe.get_doc(
			{
				"doctype": "Event Registration",
				"event": event_name,
				"user": self.user,
				"first_name": "Test",
				"last_name": "User",
				"email": self.user,
			}
		)
		reg.flags.ignore_permissions = True
		reg.insert()
		reg.submit()
		return reg.name

	def _cleanup(self):
		for reg_name in (self.past_reg, self.future_reg):
			doc = frappe.get_doc("Event Registration", reg_name)
			if doc.docstatus == 1:
				doc.flags.ignore_permissions = True
				doc.cancel()
			frappe.delete_doc(
				"Event Registration", reg_name, force=True, ignore_permissions=True
			)
		for ev in (self.past_event, self.future_event):
			frappe.delete_doc("Event", ev.name, force=True, ignore_permissions=True)
		for badge in frappe.get_all(
			"Booking Badge", filters={"badge_type": self.badge_type}, pluck="name"
		):
			doc = frappe.get_doc("Booking Badge", badge)
			if doc.docstatus == 1:
				doc.cancel()
			frappe.delete_doc("Booking Badge", badge, force=True, ignore_permissions=True)
		frappe.delete_doc(
			"Booking Badge Type", self.badge_type, force=True, ignore_permissions=True
		)

	def test_batch_rejected_when_any_event_in_future(self):
		from bookings.bookings.doctype.event_registration.event_registration import bulk_mark_attended

		with self.assertRaises(frappe.ValidationError):
			bulk_mark_attended([self.past_reg, self.future_reg])

		# Neither row should have been touched
		self.assertFalse(frappe.db.get_value("Event Registration", self.past_reg, "attended"))
		self.assertFalse(frappe.db.get_value("Event Registration", self.future_reg, "attended"))
		self.assertEqual(
			frappe.db.count("Booking Badge", {"user": self.user, "badge_type": self.badge_type}),
			0,
		)

	def test_batch_succeeds_when_all_events_started(self):
		from bookings.bookings.doctype.event_registration.event_registration import bulk_mark_attended

		result = bulk_mark_attended([self.past_reg])
		self.assertEqual(result["marked"], 1)
		self.assertEqual(result["granted"], 1)
		self.assertTrue(frappe.db.get_value("Event Registration", self.past_reg, "attended"))


class TestMarkAttendedFutureEventGuard(BookingsTestSuite):
	"""``mark_attended`` rejects single registrations whose event hasn't started."""

	def setUp(self):
		super().setUp()
		self.user = "test@example.com"
		self.badge_type = f"_Test Future Guard {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{"doctype": "Booking Badge Type", "badge_type": self.badge_type}
		).insert(ignore_permissions=True)
		self.event = _create_event(
			subject="_Future Class",
			grants_badge_type=self.badge_type,
			starts_on=add_to_date(nowdate(), days=7),
		)
		reg = frappe.get_doc(
			{
				"doctype": "Event Registration",
				"event": self.event.name,
				"user": self.user,
				"first_name": "Test",
				"last_name": "User",
				"email": self.user,
			}
		)
		reg.flags.ignore_permissions = True
		reg.insert()
		reg.submit()
		self.reg_name = reg.name
		self.addCleanup(self._cleanup)

	def _cleanup(self):
		doc = frappe.get_doc("Event Registration", self.reg_name)
		if doc.docstatus == 1:
			doc.flags.ignore_permissions = True
			doc.cancel()
		frappe.delete_doc(
			"Event Registration", self.reg_name, force=True, ignore_permissions=True
		)
		frappe.delete_doc("Event", self.event.name, force=True, ignore_permissions=True)
		frappe.delete_doc(
			"Booking Badge Type", self.badge_type, force=True, ignore_permissions=True
		)

	def test_mark_attended_rejects_future_event(self):
		from bookings.bookings.doctype.event_registration.event_registration import mark_attended

		with self.assertRaises(frappe.ValidationError):
			mark_attended(self.reg_name)
		self.assertFalse(
			frappe.db.get_value("Event Registration", self.reg_name, "attended")
		)
