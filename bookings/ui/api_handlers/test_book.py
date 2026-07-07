# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from datetime import datetime
from unittest.mock import patch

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
