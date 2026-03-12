# Copyright (c) 2025, Dokos SAS and Contributors
# See license.txt

from datetime import datetime, timedelta

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from bookings.bookings.api.widgets import (
	_get_booked_hours,
	_get_daily_available_hours,
	get_availability_matrix_data,
	get_booking_heatmap_data,
	get_occupancy_data,
)

ALL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class TestWidgetAvailabilityCalculations(IntegrationTestCase):
	"""Tests for the availability/occupancy calculations used by dashboard widgets."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		item_group = frappe.get_value("Item Group", {"parent_item_group": ""})

		# Calendar with weekday 08:00–18:00 (10h/day)
		cls.calendar_weekday = frappe.get_doc(
			{
				"doctype": "Booking Availability",
				"title": "_Test Widget Calendar Weekday",
				"slots": [
					{"day": d, "start_time": "08:00:00", "end_time": "18:00:00"}
					for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
				],
			}
		).insert(ignore_if_duplicate=True)

		# Calendar with evening slots 18:00–22:00 (4h/day) on weekdays
		cls.calendar_evening = frappe.get_doc(
			{
				"doctype": "Booking Availability",
				"title": "_Test Widget Calendar Evening",
				"slots": [
					{"day": d, "start_time": "18:00:00", "end_time": "22:00:00"}
					for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
				],
			}
		).insert(ignore_if_duplicate=True)

		# Calendar with overlapping slot: 09:00–14:00 on Monday (overlaps with weekday 08:00–18:00)
		cls.calendar_overlap = frappe.get_doc(
			{
				"doctype": "Booking Availability",
				"title": "_Test Widget Calendar Overlap",
				"slots": [
					{"day": "Monday", "start_time": "09:00:00", "end_time": "14:00:00"},
				],
			}
		).insert(ignore_if_duplicate=True)

		# Resource A: single pricing row → weekday calendar, simultaneous=1
		cls.resource_a = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "_Test Widget Resource A",
				"item_group": item_group,
				"simultaneous_bookings_allowed": 1,
				"disabled": 0,
				"prices": [{"uom": "Hour", "rate": 10, "availability": cls.calendar_weekday.name}],
			}
		).insert(ignore_if_duplicate=True)

		# Resource B: two pricing rows → disjoint availabilities, simultaneous=2
		cls.resource_b = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "_Test Widget Resource B",
				"item_group": item_group,
				"simultaneous_bookings_allowed": 2,
				"disabled": 0,
				"prices": [
					{"uom": "Hour", "rate": 10, "availability": cls.calendar_weekday.name},
					{"uom": "Half-day", "rate": 30, "availability": cls.calendar_evening.name},
				],
			}
		).insert(ignore_if_duplicate=True)

		# Resource C: two pricing rows with overlapping availability, simultaneous=1
		cls.resource_c = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "_Test Widget Resource C",
				"item_group": item_group,
				"simultaneous_bookings_allowed": 1,
				"disabled": 0,
				"prices": [
					{"uom": "Hour", "rate": 10, "availability": cls.calendar_weekday.name},
					{"uom": "Half-day", "rate": 30, "availability": cls.calendar_overlap.name},
				],
			}
		).insert(ignore_if_duplicate=True)

		# Resource D: no pricing rows → should return 0 capacity
		cls.resource_d = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "_Test Widget Resource D",
				"item_group": item_group,
				"simultaneous_bookings_allowed": 1,
				"disabled": 0,
			}
		).insert(ignore_if_duplicate=True)

		# Disabled resource — should be excluded from widget results
		cls.resource_disabled = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "_Test Widget Resource Disabled",
				"item_group": item_group,
				"simultaneous_bookings_allowed": 1,
				"disabled": 1,
			}
		).insert(ignore_if_duplicate=True)

	@classmethod
	def tearDownClass(cls):
		# Delete bookings first (foreign key refs)
		for name in frappe.get_all(
			"Resource Booking",
			filters={
				"booking_resource": [
					"in",
					[
						cls.resource_a.name,
						cls.resource_b.name,
						cls.resource_c.name,
						cls.resource_d.name,
					],
				]
			},
			pluck="name",
		):
			frappe.delete_doc("Resource Booking", name, ignore_permissions=True, force=True)

		for resource in [
			cls.resource_disabled,
			cls.resource_d,
			cls.resource_c,
			cls.resource_b,
			cls.resource_a,
		]:
			resource.reload()
			resource.delete(ignore_permissions=True)

		for calendar in [cls.calendar_overlap, cls.calendar_evening, cls.calendar_weekday]:
			calendar.delete(ignore_permissions=True)

		super().tearDownClass()

	# ─── Helpers ──────────────────────────────────────────────────

	def _make_booking(self, resource, starts_on, ends_on, status="Confirmed"):
		booking = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": resource.name,
				"starts_on": starts_on,
				"ends_on": ends_on,
				"status": status,
			}
		)
		booking.insert(ignore_permissions=True)
		self.addCleanup(booking.delete, ignore_permissions=True)
		return booking

	def _next_weekday(self, weekday_index):
		"""Return the next date matching the given weekday (0=Monday)."""
		d = getdate(today())
		days_ahead = weekday_index - d.weekday()
		if days_ahead <= 0:
			days_ahead += 7
		return add_days(d, days_ahead)

	# ─── _get_daily_available_hours ───────────────────────────────

	def test_single_availability_returns_correct_hours(self):
		"""Resource A: weekday calendar 08–18 = 10h on a Monday."""
		hours = _get_daily_available_hours(self.resource_a.name, 0)  # Monday
		self.assertEqual(hours, 10.0)

	def test_no_availability_on_weekend(self):
		"""Resource A: weekday-only calendar returns 0h on Saturday."""
		hours = _get_daily_available_hours(self.resource_a.name, 5)  # Saturday
		self.assertEqual(hours, 0.0)

	def test_disjoint_availabilities_sum(self):
		"""Resource B: weekday 08–18 + evening 18–22 = 14h on a Tuesday."""
		hours = _get_daily_available_hours(self.resource_b.name, 1)  # Tuesday
		self.assertEqual(hours, 14.0)

	def test_overlapping_availabilities_merge(self):
		"""Resource C: weekday 08–18 + overlap 09–14 → merged 08–18 = 10h on Monday."""
		hours = _get_daily_available_hours(self.resource_c.name, 0)  # Monday
		self.assertEqual(hours, 10.0)

	def test_no_pricing_returns_zero(self):
		"""Resource D: no pricing rows → 0h."""
		hours = _get_daily_available_hours(self.resource_d.name, 0)
		self.assertEqual(hours, 0.0)

	# ─── _get_booked_hours ────────────────────────────────────────

	def test_booking_within_day(self):
		"""A 2h booking fully within the day returns 2h."""
		monday = self._next_weekday(0)
		starts = datetime(monday.year, monday.month, monday.day, 10, 0, 0)
		ends = datetime(monday.year, monday.month, monday.day, 12, 0, 0)
		self._make_booking(self.resource_a, starts, ends)

		day_start = datetime(monday.year, monday.month, monday.day, 0, 0, 0)
		day_end = datetime(monday.year, monday.month, monday.day, 23, 59, 59)
		hours = _get_booked_hours(self.resource_a.name, day_start, day_end)
		self.assertAlmostEqual(hours, 2.0, places=2)

	def test_booking_spanning_midnight_is_clipped(self):
		"""A booking from 22:00 to next day 02:00 is clipped to 2h on the first day."""
		monday = self._next_weekday(0)
		tuesday = add_days(monday, 1)
		starts = datetime(monday.year, monday.month, monday.day, 22, 0, 0)
		ends = datetime(tuesday.year, tuesday.month, tuesday.day, 2, 0, 0)
		self._make_booking(self.resource_a, starts, ends)

		day_start = datetime(monday.year, monday.month, monday.day, 0, 0, 0)
		day_end = datetime(monday.year, monday.month, monday.day, 23, 59, 59)
		hours = _get_booked_hours(self.resource_a.name, day_start, day_end)
		# 22:00 → 23:59:59 ≈ 1.9997h
		self.assertAlmostEqual(hours, 2.0, places=1)

	def test_cancelled_bookings_excluded(self):
		"""Cancelled bookings are not counted."""
		monday = self._next_weekday(0)
		starts = datetime(monday.year, monday.month, monday.day, 10, 0, 0)
		ends = datetime(monday.year, monday.month, monday.day, 12, 0, 0)
		self._make_booking(self.resource_a, starts, ends, status="Cancelled")

		day_start = datetime(monday.year, monday.month, monday.day, 0, 0, 0)
		day_end = datetime(monday.year, monday.month, monday.day, 23, 59, 59)
		hours = _get_booked_hours(self.resource_a.name, day_start, day_end)
		self.assertEqual(hours, 0.0)

	def test_multiple_bookings_sum(self):
		"""Two non-overlapping bookings sum their hours."""
		monday = self._next_weekday(0)
		self._make_booking(
			self.resource_a,
			datetime(monday.year, monday.month, monday.day, 9, 0, 0),
			datetime(monday.year, monday.month, monday.day, 10, 0, 0),
		)
		self._make_booking(
			self.resource_a,
			datetime(monday.year, monday.month, monday.day, 14, 0, 0),
			datetime(monday.year, monday.month, monday.day, 16, 0, 0),
		)

		day_start = datetime(monday.year, monday.month, monday.day, 0, 0, 0)
		day_end = datetime(monday.year, monday.month, monday.day, 23, 59, 59)
		hours = _get_booked_hours(self.resource_a.name, day_start, day_end)
		self.assertAlmostEqual(hours, 3.0, places=2)

	# ─── get_availability_matrix_data ─────────────────────────────

	def test_matrix_returns_7_days(self):
		"""Matrix always returns exactly 7 days."""
		result = get_availability_matrix_data(start=today())
		self.assertEqual(len(result["days"]), 7)

	def test_matrix_capacity_includes_simultaneous(self):
		"""Resource B (simultaneous=2, 14h available) → capacity=28 pers.-h on a weekday."""
		monday = self._next_weekday(0)
		result = get_availability_matrix_data(start=str(monday))

		label = self.resource_b.label
		self.assertIn(label, result["resources"])

		monday_str = str(monday)
		cell = result["matrix"][label][monday_str]
		self.assertEqual(cell["capacity"], 28.0)

	def test_matrix_excludes_disabled_resources(self):
		"""Disabled resources don't appear in the matrix."""
		result = get_availability_matrix_data(start=today())
		self.assertNotIn(self.resource_disabled.label, result["resources"])

	def test_matrix_shows_booked_hours(self):
		"""A 3h booking on Monday shows booked=3.0 in the matrix."""
		monday = self._next_weekday(0)
		self._make_booking(
			self.resource_a,
			datetime(monday.year, monday.month, monday.day, 9, 0, 0),
			datetime(monday.year, monday.month, monday.day, 12, 0, 0),
		)

		result = get_availability_matrix_data(start=str(monday))
		cell = result["matrix"][self.resource_a.label][str(monday)]
		self.assertEqual(cell["booked"], 3.0)
		self.assertEqual(cell["capacity"], 10.0)

	# ─── get_occupancy_data ───────────────────────────────────────

	def test_occupancy_returns_all_active_resources(self):
		"""All non-disabled test resources appear in occupancy data."""
		result = get_occupancy_data()
		labels = [r["label"] for r in result]

		self.assertIn(self.resource_a.label, labels)
		self.assertIn(self.resource_b.label, labels)
		self.assertNotIn(self.resource_disabled.label, labels)

	def test_occupancy_zero_capacity_for_no_pricing(self):
		"""Resource D (no pricing) → capacity=0."""
		result = get_occupancy_data()
		entry = next(r for r in result if r["label"] == self.resource_d.label)
		self.assertEqual(entry["capacity"], 0.0)

	# ─── get_booking_heatmap_data ─────────────────────────────────

	def test_heatmap_counts_bookings_per_day(self):
		"""Two bookings on the same day count as 2."""
		monday = self._next_weekday(0)
		end_of_day = str(datetime(monday.year, monday.month, monday.day, 23, 59, 59))
		baseline = get_booking_heatmap_data(start=str(monday), end=end_of_day).get(str(monday), 0)

		self._make_booking(
			self.resource_a,
			datetime(monday.year, monday.month, monday.day, 9, 0, 0),
			datetime(monday.year, monday.month, monday.day, 10, 0, 0),
		)
		self._make_booking(
			self.resource_a,
			datetime(monday.year, monday.month, monday.day, 14, 0, 0),
			datetime(monday.year, monday.month, monday.day, 15, 0, 0),
		)

		result = get_booking_heatmap_data(start=str(monday), end=end_of_day)
		self.assertEqual(result.get(str(monday), 0), baseline + 2)

	def test_heatmap_excludes_cancelled(self):
		"""Cancelled bookings don't appear in heatmap counts."""
		monday = self._next_weekday(0)
		end_of_day = str(datetime(monday.year, monday.month, monday.day, 23, 59, 59))
		baseline = get_booking_heatmap_data(start=str(monday), end=end_of_day).get(str(monday), 0)

		self._make_booking(
			self.resource_a,
			datetime(monday.year, monday.month, monday.day, 9, 0, 0),
			datetime(monday.year, monday.month, monday.day, 10, 0, 0),
			status="Cancelled",
		)

		result = get_booking_heatmap_data(start=str(monday), end=end_of_day)
		self.assertEqual(result.get(str(monday), 0), baseline)
