# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from datetime import datetime
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import get_datetime, getdate

from bookings.ui.api_handlers import book

# 2026-06-24 is a Wednesday.
WEDNESDAY = "2026-06-24"
# get_start_of_week_index() returns 0 = Sunday … 6 = Saturday (Frappe's Weekday enum).
MONDAY_INDEX = 1
SUNDAY_INDEX = 0


class TestWeekSnapping(FrappeTestCase):
	def test_start_of_week_with_monday_setting(self):
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			# Monday of the week containing the Wednesday.
			self.assertEqual(book.get_start_of_week(WEDNESDAY), getdate("2026-06-22"))

	def test_start_of_week_with_sunday_setting(self):
		with patch.object(book, "get_start_of_week_index", return_value=SUNDAY_INDEX):
			# The preceding Sunday.
			self.assertEqual(book.get_start_of_week(WEDNESDAY), getdate("2026-06-21"))

	def test_start_of_week_is_idempotent(self):
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			monday = book.get_start_of_week(WEDNESDAY)
			self.assertEqual(book.get_start_of_week(monday), monday)

	def test_partial_range_snaps_to_full_calendar_week(self):
		"""A two-day mid-week range must cover the whole calendar week (issue #182)."""
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			start, end = book._snap_to_calendar_weeks("2026-06-24 10:00:00", "2026-06-26 12:00:00")
		self.assertEqual(start, get_datetime("2026-06-22 00:00:00"))
		self.assertEqual(end, get_datetime("2026-06-29 00:00:00"))
		# Exactly one week, so the weekly rate applies once (quantity = 1).
		self.assertEqual((end - start).days, 7)

	def test_already_aligned_week_is_unchanged(self):
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			start, end = book._snap_to_calendar_weeks("2026-06-22 00:00:00", "2026-06-29 00:00:00")
		self.assertEqual(start, get_datetime("2026-06-22 00:00:00"))
		self.assertEqual(end, get_datetime("2026-06-29 00:00:00"))

	def test_zero_length_range_still_books_one_week(self):
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			start, end = book._snap_to_calendar_weeks("2026-06-24 00:00:00", "2026-06-24 00:00:00")
		self.assertEqual((end - start).days, 7)

	def test_multi_week_range_snaps_to_whole_weeks(self):
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			# Wednesday to the Wednesday nine days later spans two calendar weeks.
			start, end = book._snap_to_calendar_weeks("2026-06-24 09:00:00", "2026-07-03 18:00:00")
		self.assertEqual(start, get_datetime("2026-06-22 00:00:00"))
		self.assertEqual(end, get_datetime("2026-07-06 00:00:00"))
		self.assertEqual((end - start).days, 14)

	def test_snap_respects_week_multiple_for_multi_week_uom(self):
		"""A multi-week UOM (e.g. a fortnight, value=2) snaps to whole periods so the
		quantity never comes out fractional."""
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			# Picking a single week with a 2-week UOM rounds the span up to two weeks.
			start, end = book._snap_to_calendar_weeks(
				"2026-06-24 09:00:00", "2026-06-26 12:00:00", week_multiple=2
			)
		self.assertEqual(start, get_datetime("2026-06-22 00:00:00"))
		self.assertEqual(end, get_datetime("2026-07-06 00:00:00"))
		self.assertEqual((end - start).days, 14)

	def test_get_period_for_date_week_matches_start_of_week(self):
		"""The refactored Week branch keeps the documented Monday→Sunday behavior."""
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			period_start, period_end = book.get_period_for_date(WEDNESDAY, "Week", 1)
		self.assertEqual(getdate(period_start), getdate("2026-06-22"))
		# Inclusive last day of the week (Sunday).
		self.assertEqual(getdate(period_end), getdate("2026-06-28"))


# 2026-07-13 is a Monday.
class TestAvailabilityWindow(FrappeTestCase):
	"""The Week booking spans the price's open-hours window (e.g. Mon 09:00 → Fri
	18:00), not the full midnight-to-midnight calendar week, and still bills whole
	weeks (issue #182)."""

	def _resource(self, uom="Week", calendar="Semaine standard"):
		return frappe._dict(prices=[frappe._dict(uom=uom, availability=calendar)])

	def _slots(self, days, start="09:00:00", end="18:00:00"):
		return [frappe._dict(day=d, start_time=start, end_time=end) for d in days]

	def test_window_spans_open_days_and_hours(self):
		slots = self._slots(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
		with patch.object(book.frappe, "get_all", return_value=slots):
			start, end = book._availability_window(self._resource(), "Week", getdate("2026-07-13"), 1)
		self.assertEqual(start, get_datetime("2026-07-13 09:00:00"))  # Monday 09:00
		self.assertEqual(end, get_datetime("2026-07-17 18:00:00"))  # Friday 18:00

	def test_window_spans_first_and_last_week_for_multi_week(self):
		slots = self._slots(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
		with patch.object(book.frappe, "get_all", return_value=slots):
			start, end = book._availability_window(self._resource(), "Week", getdate("2026-07-13"), 2)
		self.assertEqual(start, get_datetime("2026-07-13 09:00:00"))  # week 1 Monday
		self.assertEqual(end, get_datetime("2026-07-24 18:00:00"))  # week 2 Friday

	def test_window_uses_earliest_start_and_latest_end(self):
		slots = [
			frappe._dict(day="Monday", start_time="08:00:00", end_time="13:00:00"),
			frappe._dict(day="Monday", start_time="14:00:00", end_time="18:30:00"),
			frappe._dict(day="Friday", start_time="09:00:00", end_time="17:00:00"),
		]
		with patch.object(book.frappe, "get_all", return_value=slots):
			start, end = book._availability_window(self._resource(), "Week", getdate("2026-07-13"), 1)
		self.assertEqual(start, get_datetime("2026-07-13 08:00:00"))  # earliest Monday slot
		self.assertEqual(end, get_datetime("2026-07-17 17:00:00"))  # latest Friday slot

	def test_window_is_none_without_availability_calendar(self):
		resource = frappe._dict(prices=[frappe._dict(uom="Week", availability=None)])
		self.assertIsNone(book._availability_window(resource, "Week", getdate("2026-07-13"), 1))

	def test_resolve_week_booking_uses_window_and_bills_one_week(self):
		slots = self._slots(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
		conversion = frappe._dict(target_type="Week", value=1)
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX), patch.object(
			book.frappe, "get_all", return_value=slots
		):
			# A click on Wednesday the 15th.
			start, end, quantity, all_day = book._resolve_week_booking(
				self._resource(), "Week", get_datetime("2026-07-15 12:00:00"), get_datetime("2026-07-16 00:00:00"), conversion
			)
		self.assertEqual(start, get_datetime("2026-07-13 09:00:00"))
		self.assertEqual(end, get_datetime("2026-07-17 18:00:00"))
		self.assertEqual(quantity, 1)
		self.assertEqual(all_day, 0)

	def test_resolve_week_booking_falls_back_to_full_week_without_availability(self):
		resource = frappe._dict(prices=[frappe._dict(uom="Week", availability=None)])
		conversion = frappe._dict(target_type="Week", value=1)
		with patch.object(book, "get_start_of_week_index", return_value=MONDAY_INDEX):
			start, end, quantity, all_day = book._resolve_week_booking(
				resource, "Week", get_datetime("2026-07-15 12:00:00"), get_datetime("2026-07-16 00:00:00"), conversion
			)
		self.assertEqual(start, get_datetime("2026-07-13 00:00:00"))  # whole week, midnight
		self.assertEqual(end, get_datetime("2026-07-20 00:00:00"))
		self.assertEqual(quantity, 1)
		self.assertEqual(all_day, 1)
