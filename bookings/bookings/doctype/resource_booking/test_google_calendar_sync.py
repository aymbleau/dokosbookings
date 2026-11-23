# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from google.auth.exceptions import RefreshError

from bookings.bookings.doctype.resource_booking.resource_booking import (
	ResourceBookingGCalSync,
	delete_event_in_google_calendar,
)

# ---------------------------------------------------------------------------
# Sample GCal event payloads
# ---------------------------------------------------------------------------

_GCAL_DATETIME_EVENT = {
	"id": "rb_gcal_001",
	"summary": "Coworking Session - Alice",
	"description": "Full day coworking",
	"status": "confirmed",
	"start": {"dateTime": "2024-01-15T09:00:00Z", "timeZone": "UTC"},
	"end": {"dateTime": "2024-01-15T17:00:00Z", "timeZone": "UTC"},
}

_GCAL_ALL_DAY_EVENT = {
	"id": "rb_gcal_002",
	"summary": "Desk Reservation",
	"description": None,
	"status": "confirmed",
	"start": {"date": "2024-01-15"},
	"end": {"date": "2024-01-16"},
}

_GCAL_RECURRING_EVENT = {
	"id": "rb_gcal_003",
	"summary": "Weekly Office",
	"description": "Recurring desk booking",
	"status": "confirmed",
	"start": {"dateTime": "2024-01-15T08:00:00Z", "timeZone": "UTC"},
	"end": {"dateTime": "2024-01-15T18:00:00Z", "timeZone": "UTC"},
}

_RRULE = "RRULE:FREQ=WEEKLY;BYDAY=MO"

_BOOKING_RESOURCE = "Coworking Space A"
_RESOURCE_COLOR = "#6195ff"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class _MockDoc:
	"""Lightweight stand-in for a Frappe document in unit tests."""

	def __init__(self, **kwargs):
		self.flags = MagicMock()
		self.flags.pulled_from_google_calendar = False
		self._data = kwargs
		for k, v in kwargs.items():
			setattr(self, k, v)

	def get(self, key, default=None):
		return self._data.get(key, default)

	def db_set(self, *args, **kwargs):
		pass

	def insert(self, **kwargs):
		pass

	def save(self):
		pass

	def update(self, fields):
		self._data.update(fields)
		for k, v in fields.items():
			setattr(self, k, v)

	def set_status(self, status):
		self._data["status"] = status
		self.status = status

	def delete(self):
		pass


# ---------------------------------------------------------------------------
# Tests: ResourceBookingGCalSync
# ---------------------------------------------------------------------------


class TestResourceBookingGCalSync(FrappeTestCase):
	def setUp(self):
		self.sync = ResourceBookingGCalSync()
		self.account = _MockDoc(
			name="Room Calendar",
			google_calendar_id="room@example.com",
		)

	# --- get_frappe_doc ---

	@patch.object(frappe, "get_doc")
	@patch.object(frappe.db, "exists")
	def test_get_frappe_doc_returns_doc_when_event_id_matches(self, mock_exists, mock_get_doc):
		mock_exists.return_value = "STO-BOOK-2024-00001"
		mock_get_doc.return_value = _MockDoc(name="STO-BOOK-2024-00001", title="Alice - Coworking Space A")
		result = self.sync.get_frappe_doc({"id": "rb_gcal_001"})
		self.assertIsNotNone(result)
		mock_exists.assert_called_once_with("Resource Booking", {"google_calendar_event_id": "rb_gcal_001"})

	@patch.object(frappe.db, "exists")
	def test_get_frappe_doc_returns_none_when_not_found(self, mock_exists):
		mock_exists.return_value = None
		result = self.sync.get_frappe_doc({"id": "nonexistent"})
		self.assertIsNone(result)

	# --- build_frappe_doc_fields ---

	@patch(
		"bookings.bookings.doctype.resource_booking.resource_booking.get_calendar_resource",
		return_value=(_BOOKING_RESOURCE, _RESOURCE_COLOR),
	)
	def test_build_frappe_doc_fields_maps_standard_event(self, mock_resource):
		with patch.object(
			self.sync, "parse_gcal_datetimes", return_value=("2024-01-15 09:00:00", "2024-01-15 17:00:00")
		):
			fields = self.sync.build_frappe_doc_fields(self.account, _GCAL_DATETIME_EVENT, None)

		self.assertIsNotNone(fields)
		self.assertEqual(fields["booking_resource"], _BOOKING_RESOURCE)
		self.assertEqual(fields["color"], _RESOURCE_COLOR)
		self.assertEqual(fields["title"], "Coworking Session - Alice")
		self.assertEqual(fields["notes"], "Full day coworking")
		self.assertEqual(fields["google_calendar_event_id"], "rb_gcal_001")
		self.assertEqual(fields["google_calendar"], "Room Calendar")
		self.assertEqual(fields["google_calendar_id"], "room@example.com")
		self.assertEqual(fields["sync_with_google_calendar"], 1)
		self.assertEqual(fields["starts_on"], "2024-01-15 09:00:00")
		self.assertEqual(fields["ends_on"], "2024-01-15 17:00:00")
		self.assertEqual(fields["status"], "Confirmed")

	@patch(
		"bookings.bookings.doctype.resource_booking.resource_booking.get_calendar_resource",
		return_value=(_BOOKING_RESOURCE, _RESOURCE_COLOR),
	)
	def test_build_frappe_doc_fields_sets_all_day_for_date_only_events(self, mock_resource):
		with patch.object(
			self.sync, "parse_gcal_datetimes", return_value=("2024-01-15 00:00:00", "2024-01-16 00:00:00")
		):
			fields = self.sync.build_frappe_doc_fields(self.account, _GCAL_ALL_DAY_EVENT, None)
		self.assertEqual(fields["all_day"], 1)

	@patch(
		"bookings.bookings.doctype.resource_booking.resource_booking.get_calendar_resource",
		return_value=(_BOOKING_RESOURCE, _RESOURCE_COLOR),
	)
	def test_build_frappe_doc_fields_sets_timed_event_all_day_to_zero(self, mock_resource):
		with patch.object(
			self.sync, "parse_gcal_datetimes", return_value=("2024-01-15 09:00:00", "2024-01-15 17:00:00")
		):
			fields = self.sync.build_frappe_doc_fields(self.account, _GCAL_DATETIME_EVENT, None)
		self.assertEqual(fields["all_day"], 0)

	@patch(
		"bookings.bookings.doctype.resource_booking.resource_booking.get_calendar_resource",
		return_value=(_BOOKING_RESOURCE, _RESOURCE_COLOR),
	)
	def test_build_frappe_doc_fields_maps_recurrence_rule(self, mock_resource):
		with patch.object(
			self.sync, "parse_gcal_datetimes", return_value=("2024-01-15 08:00:00", "2024-01-15 18:00:00")
		):
			fields = self.sync.build_frappe_doc_fields(self.account, _GCAL_RECURRING_EVENT, _RRULE)
		self.assertEqual(fields["rrule"], _RRULE)
		self.assertEqual(fields["repeat_this_event"], 1)

	@patch(
		"bookings.bookings.doctype.resource_booking.resource_booking.get_calendar_resource",
		return_value=(_BOOKING_RESOURCE, _RESOURCE_COLOR),
	)
	def test_build_frappe_doc_fields_no_recurrence(self, mock_resource):
		with patch.object(
			self.sync, "parse_gcal_datetimes", return_value=("2024-01-15 09:00:00", "2024-01-15 17:00:00")
		):
			fields = self.sync.build_frappe_doc_fields(self.account, _GCAL_DATETIME_EVENT, None)
		self.assertEqual(fields["repeat_this_event"], 0)
		self.assertIsNone(fields["rrule"])

	@patch(
		"bookings.bookings.doctype.resource_booking.resource_booking.get_calendar_resource",
		return_value=None,
	)
	def test_build_frappe_doc_fields_throws_when_no_booking_resource(self, mock_resource):
		with patch.object(
			self.sync, "parse_gcal_datetimes", return_value=("2024-01-15 09:00:00", "2024-01-15 17:00:00")
		):
			with self.assertRaises(frappe.ValidationError):
				self.sync.build_frappe_doc_fields(self.account, _GCAL_DATETIME_EVENT, None)

	@patch(
		"bookings.bookings.doctype.resource_booking.resource_booking.get_calendar_resource",
		return_value=(_BOOKING_RESOURCE, _RESOURCE_COLOR),
	)
	def test_build_frappe_doc_fields_returns_none_when_datetimes_missing(self, mock_resource):
		with patch.object(self.sync, "parse_gcal_datetimes", return_value=(None, None)):
			with patch("frappe.log_error"):
				fields = self.sync.build_frappe_doc_fields(self.account, _GCAL_DATETIME_EVENT, None)
		self.assertIsNone(fields)

	# --- build_gcal_event_body ---

	def test_build_gcal_event_body_maps_title_and_notes(self):
		doc = _MockDoc(title="Alice - Coworking", notes="Focus day", repeat_this_event=0, rrule=None)
		body = self.sync.build_gcal_event_body(doc)
		self.assertEqual(body["summary"], "Alice - Coworking")
		self.assertEqual(body["description"], "Focus day")

	def test_build_gcal_event_body_sets_recurrence_from_rrule(self):
		doc = _MockDoc(title="Weekly Desk", notes=None, repeat_this_event=1, rrule=_RRULE)
		body = self.sync.build_gcal_event_body(doc)
		self.assertEqual(body["recurrence"], [_RRULE])

	def test_build_gcal_event_body_no_recurrence_without_rrule(self):
		doc = _MockDoc(title="One-off", notes=None, repeat_this_event=0, rrule=None)
		body = self.sync.build_gcal_event_body(doc)
		self.assertEqual(body["recurrence"], [])

	def test_build_gcal_event_body_no_recurrence_when_repeat_disabled(self):
		doc = _MockDoc(title="One-off", notes=None, repeat_this_event=0, rrule=_RRULE)
		body = self.sync.build_gcal_event_body(doc)
		self.assertEqual(body["recurrence"], [])

	# --- cancel_or_delete ---

	@patch.object(frappe, "get_all", return_value=[])
	def test_cancel_or_delete_deletes_in_cart_booking_with_no_children(self, mock_get_all):
		doc = _MockDoc(name="STO-BOOK-2024-00001", status="In cart")
		deleted = []
		doc.delete = lambda: deleted.append(True)
		self.sync.cancel_or_delete(doc)
		self.assertTrue(deleted)

	@patch.object(frappe, "get_all", return_value=[{"name": "STO-BOOK-2024-00002"}])
	def test_cancel_or_delete_sets_cancelled_for_in_cart_with_children(self, mock_get_all):
		doc = _MockDoc(name="STO-BOOK-2024-00001", status="In cart")
		cancelled = []
		doc.set_status = lambda s: cancelled.append(s)
		self.sync.cancel_or_delete(doc)
		self.assertIn("Cancelled", cancelled)

	def test_cancel_or_delete_sets_cancelled_for_confirmed_booking(self):
		doc = _MockDoc(name="STO-BOOK-2024-00001", status="Confirmed")
		cancelled = []
		doc.set_status = lambda s: cancelled.append(s)
		self.sync.cancel_or_delete(doc)
		self.assertIn("Cancelled", cancelled)

	def test_cancel_or_delete_sets_cancelled_for_not_confirmed_booking(self):
		doc = _MockDoc(name="STO-BOOK-2024-00001", status="Not confirmed")
		cancelled = []
		doc.set_status = lambda s: cancelled.append(s)
		self.sync.cancel_or_delete(doc)
		self.assertIn("Cancelled", cancelled)

	@patch.object(frappe, "get_all", return_value=[])
	def test_cancel_or_delete_falls_back_to_cancelled_when_link_exists(self, mock_get_all):
		doc = _MockDoc(name="STO-BOOK-2024-00001", status="In cart")
		cancelled = []

		def _raise_link_error():
			raise frappe.LinkExistsError

		doc.delete = _raise_link_error
		doc.set_status = lambda s: cancelled.append(s)
		self.sync.cancel_or_delete(doc)
		self.assertIn("Cancelled", cancelled)

	# --- Integration with base class: pull_delete flow ---

	@patch.object(frappe, "get_all", return_value=[])
	@patch.object(frappe.db, "exists")
	@patch.object(frappe, "get_doc")
	def test_pull_delete_deletes_in_cart_booking(self, mock_get_doc, mock_exists, mock_get_all):
		booking = _MockDoc(name="STO-BOOK-2024-00001", status="In cart")
		deleted = []
		booking.delete = lambda: deleted.append(True)
		mock_exists.return_value = "STO-BOOK-2024-00001"
		mock_get_doc.return_value = booking

		account = _MockDoc(name="Room Calendar")
		self.sync.pull_delete(account, {"id": "rb_gcal_001"})

		self.assertTrue(booking.flags.pulled_from_google_calendar)
		self.assertTrue(deleted)

	@patch.object(frappe.db, "exists")
	@patch.object(frappe, "get_doc")
	def test_pull_delete_cancels_confirmed_booking(self, mock_get_doc, mock_exists):
		booking = _MockDoc(name="STO-BOOK-2024-00001", status="Confirmed")
		cancelled = []
		booking.set_status = lambda s: cancelled.append(s)
		mock_exists.return_value = "STO-BOOK-2024-00001"
		mock_get_doc.return_value = booking

		account = _MockDoc(name="Room Calendar")
		self.sync.pull_delete(account, {"id": "rb_gcal_001"})

		self.assertTrue(booking.flags.pulled_from_google_calendar)
		self.assertIn("Cancelled", cancelled)

	# --- Integration: should_push guards ---

	def test_should_push_blocked_for_resource_booking_pulled_from_gcal(self):
		doc = _MockDoc(sync_with_google_calendar=1, google_calendar="Room Calendar")
		doc.flags.pulled_from_google_calendar = True
		self.assertFalse(self.sync.should_push(doc))

	@patch.object(
		frappe.db,
		"get_value",
		return_value=frappe._dict(push_to_google_calendar=1, authorization_status="Connected"),
	)
	def test_should_push_allowed_for_synced_confirmed_booking(self, mock_get_value):
		doc = _MockDoc(sync_with_google_calendar=1, google_calendar="Room Calendar")
		doc.flags.pulled_from_google_calendar = False
		self.assertTrue(self.sync.should_push(doc))


class TestDeleteEventInGoogleCalendar(FrappeTestCase):
	"""An invalid Google authorization must not block the deletion of a booking."""

	@patch("bookings.bookings.doctype.resource_booking.resource_booking.frappe.msgprint")
	@patch("bookings.bookings.doctype.resource_booking.resource_booking.frappe.log_error")
	@patch("bookings.bookings.doctype.resource_booking.resource_booking._gcal_sync")
	def test_refresh_error_is_logged_and_does_not_raise(self, mock_sync, mock_log, mock_msgprint):
		mock_sync.push_delete.side_effect = RefreshError("invalid_grant: Bad Request")
		doc = _MockDoc(name="RB-TEST-0001")

		delete_event_in_google_calendar(doc, "on_trash")

		mock_log.assert_called_once()
		mock_msgprint.assert_called_once()

	@patch("bookings.bookings.doctype.resource_booking.resource_booking.frappe.log_error")
	@patch("bookings.bookings.doctype.resource_booking.resource_booking._gcal_sync")
	def test_no_error_means_no_log(self, mock_sync, mock_log):
		delete_event_in_google_calendar(_MockDoc(name="RB-TEST-0002"), "on_trash")

		mock_sync.push_delete.assert_called_once()
		mock_log.assert_not_called()
