# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from datetime import datetime
from typing import ClassVar
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase
from frappe.utils import add_days, getdate, nowdate

from bookings.bookings.doctype.booking_settings.booking_settings import (
	_get_weekly_digest_recipients,
	send_weekly_event_digest,
)
from bookings.tests.utils import BookingsTestSuite

try:
	from frappe.email.doctype.email_group.test_utils import make_email_group
except ImportError:
	# Dodock versions where an Email Group has no mandatory type and legal basis
	def make_email_group(title):
		return frappe.get_doc({"doctype": "Email Group", "title": title}).insert()


class UnitTestBookingSettings(UnitTestCase):
	"""
	Unit tests for _get_weekly_digest_recipients.
	All database access is mocked — no DB required.
	"""

	def _settings(self, **kwargs):
		settings = {
			"weekly_digest_recipient_type": "Role",
			"weekly_digest_role": None,
			"weekly_digest_email_group": None,
		}

		settings.update(kwargs)

		return frappe._dict(settings)

	# ── guard clauses ──────────────────────────────────────────────────────────

	def test_empty_when_type_is_role_and_role_not_set(self):
		self.assertEqual(_get_weekly_digest_recipients(self._settings()), [])

	def test_empty_when_type_is_email_group_and_group_not_set(self):
		settings = self._settings(weekly_digest_recipient_type="Email Group")
		self.assertEqual(_get_weekly_digest_recipients(settings), [])

	def test_empty_for_unrecognised_recipient_type(self):
		settings = self._settings(
			weekly_digest_recipient_type="Fax",
			weekly_digest_role="System Manager",
		)
		self.assertEqual(_get_weekly_digest_recipients(settings), [])

	# ── role path ──────────────────────────────────────────────────────────────

	@patch("frappe.get_all")
	def test_role_returns_emails_of_enabled_users(self, mock_get_all):
		mock_get_all.side_effect = [
			["alice", "bob"],  # Has Role → user names
			["alice@example.com", "bob@example.com"],  # User → emails
		]
		settings = self._settings(weekly_digest_role="Venue Manager")
		self.assertEqual(
			_get_weekly_digest_recipients(settings),
			["alice@example.com", "bob@example.com"],
		)

	@patch("frappe.get_all")
	def test_role_returns_empty_when_no_user_has_that_role(self, mock_get_all):
		mock_get_all.return_value = []  # Has Role query returns nothing
		settings = self._settings(weekly_digest_role="Extremely Rare Role")
		self.assertEqual(_get_weekly_digest_recipients(settings), [])
		# The User query must be short-circuited — only one DB call total
		self.assertEqual(mock_get_all.call_count, 1)

	# ── email group path ───────────────────────────────────────────────────────

	@patch("frappe.get_all")
	def test_email_group_returns_member_emails(self, mock_get_all):
		mock_get_all.return_value = ["newsletter@example.com", "team@example.com"]
		settings = self._settings(
			weekly_digest_recipient_type="Email Group",
			weekly_digest_email_group="My Newsletter",
		)
		self.assertEqual(
			_get_weekly_digest_recipients(settings),
			["newsletter@example.com", "team@example.com"],
		)

	@patch("frappe.get_all")
	def test_email_group_returns_empty_when_group_has_no_members(self, mock_get_all):
		mock_get_all.return_value = []
		settings = self._settings(
			weekly_digest_recipient_type="Email Group",
			weekly_digest_email_group="Empty Group",
		)
		self.assertEqual(_get_weekly_digest_recipients(settings), [])


class IntegrationTestBookingSettings(BookingsTestSuite):
	"""
	Integration tests for send_weekly_event_digest.
	Uses the real database for events and recipients; mocks frappe.sendmail.
	"""

	_DIGEST_FIELDS: ClassVar = [
		"weekly_digest_enabled",
		"weekly_digest_weeks_ahead",
		"weekly_digest_week_day",
		"weekly_digest_day_hour",
		"weekly_digest_recipient_type",
		"weekly_digest_role",
		"weekly_digest_email_group",
		"weekly_digest_last_sent",
	]

	def setUp(self):
		# Snapshot originals so tearDown can fully restore them
		self._original = {f: frappe.db.get_single_value("Booking Settings", f) for f in self._DIGEST_FIELDS}
		self._set_digest_settings(
			weekly_digest_enabled=0,
			weekly_digest_weeks_ahead=1,
			weekly_digest_week_day="Monday",
			weekly_digest_day_hour="09:00:00",
			weekly_digest_recipient_type="Role",
			weekly_digest_role="",
			weekly_digest_email_group="",
		)

	def tearDown(self):
		for field, value in self._original.items():
			frappe.db.set_value(
				"Booking Settings", "Booking Settings", field, value if value is not None else ""
			)

	# ── helpers ────────────────────────────────────────────────────────────────

	def _set_digest_settings(self, **kwargs):
		for field, value in kwargs.items():
			frappe.db.set_value("Booking Settings", "Booking Settings", field, value)

	def _enable_digest(self, **overrides):
		values = dict(
			weekly_digest_enabled=1,
			weekly_digest_weeks_ahead=1,
			weekly_digest_week_day="Monday",
			weekly_digest_day_hour="09:00:00",
			weekly_digest_recipient_type="Role",
			weekly_digest_role="System Manager",
			weekly_digest_email_group="",
			weekly_digest_last_sent="",
		)
		values.update(overrides)
		self._set_digest_settings(**values)

	def _make_public_event(self, *, days_ahead=1, subject="Test Digest Event", **kwargs):
		doc = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": subject,
				"event_type": "Public",
				"status": "Confirmed",
				"starts_on": f"{add_days(nowdate(), days_ahead)} 09:00:00",
				"ends_on": f"{add_days(nowdate(), days_ahead)} 10:00:00",
				**kwargs,
			}
		)
		doc.insert(ignore_permissions=True)
		self.addCleanup(frappe.delete_doc, "Event", doc.name, force=True)
		return doc

	def _make_email_group(self, *emails):
		group = make_email_group(f"Digest Test {frappe.generate_hash(length=8)}")
		self.addCleanup(frappe.delete_doc, "Email Group", group.name, force=True)
		for email in emails:
			member = frappe.get_doc(
				{"doctype": "Email Group Member", "email_group": group.name, "email": email}
			)
			member.insert(ignore_permissions=True)
			self.addCleanup(frappe.delete_doc, "Email Group Member", member.name, force=True)
		return group

	# ── early-exit behaviour ───────────────────────────────────────────────────

	def test_no_email_sent_when_digest_is_disabled(self):
		self._make_public_event()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_not_called()

	def test_no_email_sent_when_there_are_no_upcoming_events(self):
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_not_called()

	def test_error_logged_when_no_recipients_resolve(self):
		"""Digest is enabled and events exist, but no role/group configured."""
		self._make_public_event()
		self._enable_digest(weekly_digest_recipient_type="Role", weekly_digest_role="")
		with patch("frappe.sendmail") as mock_mail, patch("frappe.log_error") as mock_log:
			send_weekly_event_digest(force=True)
			mock_mail.assert_not_called()
			mock_log.assert_called_once()

	# ── recipient resolution ───────────────────────────────────────────────────

	def test_sends_to_users_with_configured_role(self):
		self._make_public_event()
		self._enable_digest(weekly_digest_recipient_type="Role", weekly_digest_role="System Manager")
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_called_once()
			recipients = mock_mail.call_args.kwargs["recipients"]
			self.assertIsInstance(recipients, list)
			self.assertGreater(len(recipients), 0)
			for email in recipients:
				self.assertIn("@", email)

	def test_sends_to_email_group_members(self):
		group = self._make_email_group("alpha@example.com", "beta@example.com")
		self._make_public_event()
		self._enable_digest(
			weekly_digest_recipient_type="Email Group",
			weekly_digest_role="",
			weekly_digest_email_group=group.name,
		)
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_called_once()
			recipients = mock_mail.call_args.kwargs["recipients"]
			self.assertIn("alpha@example.com", recipients)
			self.assertIn("beta@example.com", recipients)

	# ── event filtering ────────────────────────────────────────────────────────

	def test_cancelled_events_not_included(self):
		self._make_public_event(subject="Cancelled Event", status="Cancelled")
		self._make_public_event(subject="Confirmed Event", status="Confirmed")
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_called_once()
			subjects = [e.subject for e in mock_mail.call_args.kwargs["args"]["events"]]
			self.assertNotIn("Cancelled Event", subjects)
			self.assertIn("Confirmed Event", subjects)

	def test_private_events_not_included(self):
		self._make_public_event(subject="Private Event", event_type="Private")
		self._make_public_event(subject="Public Event", event_type="Public")
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_called_once()
			subjects = [e.subject for e in mock_mail.call_args.kwargs["args"]["events"]]
			self.assertNotIn("Private Event", subjects)
			self.assertIn("Public Event", subjects)

	def test_events_beyond_weeks_ahead_window_not_included(self):
		self._make_public_event(subject="Far Future Event", days_ahead=30)
		self._make_public_event(subject="This Week Event", days_ahead=3)
		self._enable_digest(weekly_digest_weeks_ahead=1)
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_called_once()
			subjects = [e.subject for e in mock_mail.call_args.kwargs["args"]["events"]]
			self.assertNotIn("Far Future Event", subjects)
			self.assertIn("This Week Event", subjects)

	def test_weeks_ahead_setting_extends_window(self):
		"""Setting weeks_ahead=4 should include events 4 weeks out."""
		self._make_public_event(subject="3 Weeks Away Event", days_ahead=21)
		self._enable_digest(weekly_digest_weeks_ahead=4)
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_called_once()
			subjects = [e.subject for e in mock_mail.call_args.kwargs["args"]["events"]]
			self.assertIn("3 Weeks Away Event", subjects)

	def test_all_qualifying_events_bundled_in_one_email(self):
		"""Multiple events produce exactly one sendmail call, not one per event."""
		self._make_public_event(subject="Morning Talk", days_ahead=1)
		self._make_public_event(subject="Afternoon Workshop", days_ahead=3)
		self._make_public_event(subject="Friday Meetup", days_ahead=5)
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			mock_mail.assert_called_once()
			subjects = [e.subject for e in mock_mail.call_args.kwargs["args"]["events"]]
			self.assertIn("Morning Talk", subjects)
			self.assertIn("Afternoon Workshop", subjects)
			self.assertIn("Friday Meetup", subjects)

	# ── email payload ──────────────────────────────────────────────────────────

	def test_email_uses_weekly_events_template(self):
		self._make_public_event()
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			self.assertEqual(mock_mail.call_args.kwargs["template"], "weekly_events")

	def test_email_args_contain_required_context_keys(self):
		self._make_public_event()
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			args = mock_mail.call_args.kwargs["args"]
			self.assertIn("events", args)
			self.assertIn("today", args)
			self.assertIn("next_week", args)

	def test_events_ordered_by_start_date_ascending(self):
		self._make_public_event(subject="Later Event", days_ahead=5)
		self._make_public_event(subject="Earlier Event", days_ahead=1)
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			events = mock_mail.call_args.kwargs["args"]["events"]
			start_dates = [e.starts_on for e in events]
			self.assertEqual(start_dates, sorted(start_dates))

	def test_email_args_contain_site_label(self):
		"""The site name is passed to the template so it can head the email."""
		self._make_public_event()
		self._enable_digest()
		with patch("frappe.sendmail") as mock_mail:
			send_weekly_event_digest(force=True)
			self.assertIn("site_label", mock_mail.call_args.kwargs["args"])

	# ── scheduling / idempotency ────────────────────────────────────────────────

	def test_last_sent_stamp_written_after_send(self):
		"""A successful send stamps today's date on the settings."""
		self._make_public_event()
		self._enable_digest()
		with patch("frappe.sendmail"):
			send_weekly_event_digest(force=True)
		self.assertEqual(
			getdate(frappe.db.get_single_value("Booking Settings", "weekly_digest_last_sent")),
			getdate(),
		)

	def test_scheduled_send_matches_on_hour_ignoring_minute(self):
		"""The hourly job sends when the hour matches, regardless of the minute."""
		self._make_public_event()
		self._enable_digest(weekly_digest_week_day="Monday", weekly_digest_day_hour="09:00:00")
		self._set_digest_settings(weekly_digest_last_sent="")
		monday_9_37 = datetime(2024, 1, 1, 9, 37)  # 2024-01-01 is a Monday
		with (
			patch("frappe.utils.now_datetime", return_value=monday_9_37),
			patch("frappe.sendmail") as mock_mail,
		):
			send_weekly_event_digest(force=False)
			mock_mail.assert_called_once()

	def test_scheduled_send_skipped_on_wrong_hour(self):
		self._make_public_event()
		self._enable_digest(weekly_digest_week_day="Monday", weekly_digest_day_hour="09:00:00")
		self._set_digest_settings(weekly_digest_last_sent="")
		monday_10_00 = datetime(2024, 1, 1, 10, 0)
		with (
			patch("frappe.utils.now_datetime", return_value=monday_10_00),
			patch("frappe.sendmail") as mock_mail,
		):
			send_weekly_event_digest(force=False)
			mock_mail.assert_not_called()

	def test_not_sent_twice_on_same_day(self):
		"""Once stamped for today, a second scheduled run in the same hour is a no-op."""
		self._make_public_event()
		self._enable_digest(weekly_digest_week_day="Monday", weekly_digest_day_hour="09:00:00")
		self._set_digest_settings(weekly_digest_last_sent=nowdate())
		monday_9_00 = datetime(2024, 1, 1, 9, 0)
		with (
			patch("frappe.utils.now_datetime", return_value=monday_9_00),
			patch("frappe.sendmail") as mock_mail,
		):
			send_weekly_event_digest(force=False)
			mock_mail.assert_not_called()
