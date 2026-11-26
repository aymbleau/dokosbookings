# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime
from operator import itemgetter
from typing import TYPE_CHECKING
from unittest.mock import patch

import frappe
from erpnext import get_default_company
from frappe.tests.utils import make_test_records_for_doctype
from frappe.utils import add_days, add_to_date, get_datetime, get_time, getdate

from bookings.bookings.doctype.resource_booking.resource_booking import (
	ExceptionTooManyBookings,
	ResourceBookingGCalSync,
	_get_events,
	get_availabilities,
	get_booking_count,
	get_calendar_resource,
	get_periods_over_capacity,
	get_resource_ids_for_planning,
	offset_linked_bookings,
)
from bookings.tests.utils import BookingsTestSuite

TEST_CUSTOMER = "_Test Customer 1"
TEST_USER_1 = "test@example.com"
TEST_USER_2 = "test2@example.com"
ALL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

MAX_SIMULTANEOUS_BOOKINGS_1 = 2

if TYPE_CHECKING:
	from bookings.bookings.doctype.booking_settings.booking_settings import BookingSettings


class BaseTestWithBookableItem(BookingsTestSuite):
	def setUp(self) -> None:
		make_test_records_for_doctype("Resource Booking", force=True)
		make_test_records_for_doctype("Subscription", force=True)
		make_test_records_for_doctype("Customer", force=True)
		super().setUp()

		self._old_curr_date = frappe.flags.current_date
		frappe.flags.current_date = None

		setup_booking_settings()

		for doctype, name in [
			("Booking Resource", "Coworking space - _Test Item for Resource Booking with Subscription"),
			("Booking Resource", "Rarely available coworking space"),
			("Booking Resource", "Coworking space with whole slots"),
			("Item", "Coworking space - _Test Item for Resource Booking with Subscription"),
			("Item", "Monthly subscription coworking - _Test Item for Resource Booking with Subscription"),
			("Item", "Rarely available coworking space"),
			("Item", "Coworking space with whole slots"),
			("Booking Availability", "_Test Booking Calendar for Resource Booking with Subscription"),
			("Booking Availability", "_Test Booking Calendar for Rarely available coworking space"),
			("Booking Availability", "_Test Booking Calendar for Resource Booking with Whole Slots"),
		]:
			doc_name = name
			if doc_name and frappe.db.exists(doctype, doc_name):
				try:
					frappe.delete_doc(doctype, doc_name, force=True, ignore_missing=True)
				except frappe.DoesNotExistError:
					frappe.db.delete(doctype, {"name": doc_name})

		# Wipe accumulated bookings and prices to counteract @change_settings commits
		rb = frappe.qb.DocType("Resource Booking")
		brp = frappe.qb.DocType("Booking Resource Pricing")
		sub = frappe.qb.DocType("Subscription")
		frappe.qb.from_(rb).delete().run()
		frappe.qb.from_(brp).delete().run()
		frappe.qb.from_(sub).delete().run()

		self.ITEM_BOOKABLE_1 = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "Coworking space - _Test Item for Resource Booking with Subscription",
				"item_group": frappe.get_value("Item Group", [("parent_item_group", "=", "")]),
				"sales_uom": "Hour",
				"is_stock_item": 0,
			}
		)
		self.ITEM_BOOKABLE_1.insert(ignore_if_duplicate=True)

		self.CALENDAR_1 = frappe.get_doc(
			{
				# This is the actual time slots available for your test item
				"doctype": "Booking Availability",
				"title": "_Test Booking Calendar for Resource Booking with Subscription",
				"slots": [{"day": d, "start_time": "08:00:00", "end_time": "18:00:00"} for d in ALL_DAYS],
			}
		)
		self.CALENDAR_1.insert(ignore_if_duplicate=True)

		# TODO: create resource first and use it in tests
		self.RESOURCE_1 = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": "Coworking space - _Test Item for Resource Booking with Subscription",
				"label": "Coworking space - _Test Item for Resource Booking with Subscription",
				"item_group": self.ITEM_BOOKABLE_1.item_group,
				"simultaneous_bookings_allowed": MAX_SIMULTANEOUS_BOOKINGS_1,
			}
		)
		self.RESOURCE_1.append("prices", {"rate": 10.0, "uom": "Hour", "availability": self.CALENDAR_1.name})
		self.RESOURCE_1.insert(ignore_if_duplicate=True)

		self.ITEM_SUB_1 = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "Monthly subscription coworking - _Test Item for Resource Booking with Subscription",
				"item_group": frappe.get_value("Item Group", [("parent_item_group", "=", "")]),
				"is_stock_item": 0,
				"sales_uom": "Unit",
				"booked_resource": self.RESOURCE_1.name,
				"is_recurring_item": 1,
				"recurrence_periods": [{"recurrence_period": "Monthly"}],
			}
		)
		self.ITEM_SUB_1.insert(ignore_if_duplicate=True)

		# self.ITEM_TICKET_1 = frappe.get_doc({
		# 	"doctype": "Item",
		# 	"item_code": "Coworking ticket - _Test Item for Resource Booking with Subscription",
		# 	"item_group": frappe.get_value("Item Group", [("parent_item_group", "=", "")]),
		# 	"sales_uom": "Unit",
		# })
		# self.ITEM_TICKET_1.insert(ignore_if_duplicate=True)

		self.CALENDAR_2 = frappe.get_doc(
			{
				# This is the actual time slots available for your test item
				"doctype": "Booking Availability",
				"title": "_Test Booking Calendar for Rarely available coworking space",
				"slots": [{"day": d, "start_time": "08:00:00", "end_time": "18:00:00"} for d in ALL_DAYS],
				"exceptions": [
					{
						"type": "Remove",
						"start_date": "2900-01-01",
						"end_date": "3000-12-31",
						"start_time": "",
						"end_time": "",
					},
					{
						"type": "Add",
						"start_date": "2901-01-01",
						"end_date": "2901-01-01",
						"start_time": "10:00:00",
						"end_time": "12:00:00",
					},
					{
						"type": "Add",
						"start_date": "2901-01-02",
						"end_date": "2901-01-02",
						"start_time": "",
						"end_time": "",
					},
				],
			}
		)
		self.CALENDAR_2.insert(ignore_if_duplicate=True)

		self.ITEM_BOOKABLE_2 = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "Rarely available coworking space",
				"item_group": frappe.get_value("Item Group", [("parent_item_group", "=", "")]),
				"sales_uom": "Hour",
				"is_stock_item": 0,
			}
		)
		self.ITEM_BOOKABLE_2.insert(ignore_if_duplicate=True)

		self.RESOURCE_2 = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": "Rarely available coworking space",
				"label": "Rarely available coworking space",
				"item_group": self.ITEM_BOOKABLE_2.item_group,
				"simultaneous_bookings_allowed": 1,
			}
		)
		self.RESOURCE_2.append("prices", {"rate": 10.0, "uom": "Hour", "availability": self.CALENDAR_2.name})
		self.RESOURCE_2.insert(ignore_if_duplicate=True)

		self.CALENDAR_3 = frappe.get_doc(
			{
				# This is the actual time slots available for your test item
				"doctype": "Booking Availability",
				"title": "_Test Booking Calendar for Resource Booking with Whole Slots",
				"slots": [
					{"day": d, "start_time": "08:00:00", "end_time": "18:00:00", "whole": True}
					for d in ALL_DAYS
				],
			}
		)
		self.CALENDAR_3.insert(ignore_if_duplicate=True)

		self.ITEM_BOOKABLE_3 = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "Coworking space with whole slots",
				"item_group": frappe.get_value("Item Group", [("parent_item_group", "=", "")]),
				"sales_uom": "Hour",
				"is_stock_item": 0,
				"simultaneous_bookings_allowed": 1,
			}
		)
		self.ITEM_BOOKABLE_3.insert(ignore_if_duplicate=True)

		self.RESOURCE_3 = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": self.ITEM_BOOKABLE_3.name,
				"label": "Coworking space with whole slots",
				"item_group": self.ITEM_BOOKABLE_3.item_group,
				"simultaneous_bookings_allowed": 1,
			}
		)
		self.RESOURCE_3.append("prices", {"rate": 10.0, "uom": "Hour", "availability": self.CALENDAR_3.name})
		self.RESOURCE_3.insert(ignore_if_duplicate=True)

	def tearDown(self) -> None:
		frappe.clear_cache(doctype="Booking Settings")
		frappe.flags.current_date = self._old_curr_date
		return super().tearDown()

	def makeBookingWithAutocleanup(self, *args, **kwargs):
		booking = self.makeBooking(*args, **kwargs)
		self.addCleanup(booking.delete)
		return booking

	def makeBooking(
		self,
		booked_resource: str,
		start: datetime,
		end: datetime,
		user: str | None = None,
		all_day=False,
		uom="Hour",
		status="Confirmed",
		deduct_booking_credits=0,
	):
		booking = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": booked_resource,
				"starts_on": start,
				"ends_on": end,
				"user": user,
				"status": status,
				"all_day": all_day,
				"uom": uom,
				"sync_with_google_calendar": False,
				"deduct_booking_credits": deduct_booking_credits,
			}
		)
		booking.insert()
		return booking


class BaseTestWithSubscriptionForBookableItem(BaseTestWithBookableItem):
	def makeSubscription(
		self,
		start_date,
		*,
		customer: str = TEST_CUSTOMER,
		item: dict | None = None,
		company: str = get_default_company(),
		resource_booking: bool = True,
	):
		if isinstance(start_date, date):
			pass  # ok
		elif isinstance(start_date, datetime):
			start_date = start_date.date()  # convert for convenience
		elif len(str(start_date)) != 10:
			raise ValueError(
				"testing: makeSubscription(...) start_date parameter must be a `date` object, got a "
				+ repr(type(start_date))
			)

		if not company:  # For local tests
			company = get_default_company()

		subscription = frappe.get_doc(
			doctype="Subscription",
			company=company,
			customer=customer,
			start=getdate(start_date),
			recurrence_period="Monthly",
			plans=[
				{
					"item": item,
					"qty": 1,
					"uom": "Month",
					"booking_resource": self.RESOURCE_1.name if resource_booking else None,  # type: ignore
				}
			],
		)
		subscription.insert(ignore_permissions=True)
		return subscription


class TestResourceBooking(BaseTestWithBookableItem):
	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 1, "no_overlap_per_item": 1},
	)
	def test_booking1(self):
		dt_start = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_end = add_to_date(dt_start, hours=1)  # 9:00
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end)  # Create a booking

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 0, "no_overlap_per_item": 1},
	)
	def test_booking2(self):  # identical, but without simultaneous bookings
		dt_start = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_end = add_to_date(dt_start, hours=1)  # 9:00
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end)

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 0, "no_overlap_per_item": 1},
	)
	def test_booking_overlap_exact_same_dt(self):
		dt_start = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_end = add_to_date(dt_start, hours=1)  # 9:00
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end)

		with self.assertRaises(frappe.ValidationError):
			# Here we try to book on the exact same slot: this should raise an exception.
			self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end)

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 0, "no_overlap_per_item": 1},
	)
	def test_booking_overlap_when_bigger(self):
		dt_start2 = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_start1 = add_to_date(dt_start2, hours=1)  # 9:00
		dt_end1 = add_to_date(dt_start1, hours=1)  # 10:00
		dt_end2 = add_to_date(dt_end1, hours=1)  # 11:00
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start1, dt_end1)

		with self.assertRaises(frappe.ValidationError):
			# Here we try to book "around" the existing booking.
			self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start2, dt_end2)

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 0, "no_overlap_per_item": 1},
	)
	def test_booking_no_overlap_with_start_equals_end(self):
		dt_start1 = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_end1 = add_to_date(dt_start1, hours=1)  # 9:00
		dt_start2 = dt_end1  # 9:00
		dt_end2 = add_to_date(dt_start2, hours=1)  # 10:00
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start1, dt_end1)
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start2, dt_end2)

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 0, "no_overlap_per_item": 1},
	)
	def test_booking_no_overlap_with_start_equals_end_reversed(self):
		dt_start1 = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_end1 = add_to_date(dt_start1, hours=1)  # 9:00
		dt_start2 = dt_end1  # 9:00
		dt_end2 = add_to_date(dt_start2, hours=1)  # 10:00
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start2, dt_end2)  # order is reversed
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start1, dt_end1)

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 0, "no_overlap_per_item": 0},
	)
	def test_all_kinds_of_bookings(self):
		from contextlib import contextmanager

		@contextmanager
		def make(dt_start, dt_end):
			booking = self.makeBooking(self.RESOURCE_1.name, dt_start, dt_end)  # Create a booking
			yield booking
			booking.delete()

		"""
			6  7  8  9 10~16 17 18 19 20 Timeline
			......|______________|...... Overlap?
			...AAAAAAA..BBBB..CCCCCCC... yes
			......DDDD........EEEE...... yes
			......FFFFFFFFFFFFFFFF...... yes
			...GGGGGGGGGGGGGGGGGGGGGG... yes
			...XXXX..............WWWW... NO
			......U..............V...... NO
			ZZZZ....................YYYY NO
		"""

		cases = [
			# hour start, hour end, expected number of availabilities (10)
			(7, 9, "=", 9),
			(10, 16, "=", 4),
			(17, 19, "=", 9),
			(8, 9, "=", 9),
			(17, 18, "=", 9),
			(8, 18, "=", 0),
			(7, 19, "=", 0),
			(7, 8, "=", 10),
			(18, 19, "=", 10),
			(8, 8, "=", 10),
			(18, 18, "=", 10),
			(6, 7, "=", 10),
			(19, 20, "=", 10),
		]

		dt_now = add_to_date(getdate(), days=2, hours=0, minutes=0, seconds=0)

		def t(hour):
			return add_to_date(dt_now, hours=hour)

		for start, end, op, expected in cases:
			try:
				with make(t(start), t(end)):
					availabilities = get_availabilities(
						self.RESOURCE_1.name, start=dt_now, end=add_to_date(dt_now, days=1), uom="Hour"
					)
					self.assertEqual(len(availabilities), expected)  # 10 hours between 8:00-18:00
					break
			except Exception as exc:
				raise AssertionError(f"Case: {start}, {end}, {op}, {expected}") from exc

	def test_long_uom_returns_no_slots_instead_of_raising(self):
		# A resource booked by the month (or any "long" UOM) has no minute-slot
		# availability. Callers that fan out over every resource — e.g. the desk
		# planning view — must get an empty list rather than a thrown exception
		# that aborts the whole view. "Month" is configured as month_uom in setup.
		dt_now = add_to_date(getdate(), days=2)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_now, end=add_to_date(dt_now, days=1), uom="Month"
		)
		self.assertEqual(availabilities, [])

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_availability_on_customer_interface(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)

		availabilities = get_availabilities(
			self.RESOURCE_1.name,
			start=dt_start,  # NOTE: Only the date is taken into account
			end=dt_end,
			uom="Hour",
		)
		self.assertEqual(len(availabilities), 10)  # 10 hours between 8:00-18:00

		for i, a in enumerate(availabilities):
			start: str = a["start"]
			end: str = a["end"]
			taken: int = a["number"]
			avail: int = a["total_available"]
			self.assertTrue(start.endswith(str(i + 8).rjust(2, "0") + ":00:00"))
			self.assertTrue(end.endswith(str(i + 8 + 1).rjust(2, "0") + ":00:00"))
			self.assertEqual(taken, 0)
			self.assertEqual(avail, MAX_SIMULTANEOUS_BOOKINGS_1)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_availability_in_the_future(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)

		availabilities = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities), 10)  # 10 hours between 8:00-18:00

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_availability_for_whole_slots(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=7)

		availabilities = get_availabilities(self.ITEM_BOOKABLE_3.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities), 7)  # 7 slots in the week

	def _make_set_resource(self, label, calendar, linked_resources):
		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": label,
				"item_group": self.ITEM_BOOKABLE_1.item_group,
				"sales_uom": "Hour",
				"is_stock_item": 0,
			}
		).insert(ignore_if_duplicate=True)
		resource = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": item.name,
				"label": label,
				"item_group": item.item_group,
				"simultaneous_bookings_allowed": 1,
				"linked_resources": [{"booking_resource": linked, "qty": 1} for linked in linked_resources],
			}
		)
		resource.append("prices", {"rate": 10.0, "uom": "Hour", "availability": calendar})
		resource.insert()
		return resource

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_booking_a_resource_of_a_set_removes_the_set_availability(self):
		# Regression #93: the set looked free while one of its rooms was booked on its own
		room_set = self._make_set_resource(
			"_Test Set of rooms #93", self.CALENDAR_1.name, [self.RESOURCE_2.name]
		)
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)
		before = get_availabilities(room_set.name, start=dt_start, end=dt_end, uom="Hour", user="*")
		self.assertEqual(len(before), 10)

		booked_start = add_to_date(getdate(), days=4, hours=10)
		self.makeBookingWithAutocleanup(
			self.RESOURCE_2.name, booked_start, add_to_date(booked_start, hours=1)
		)

		after = get_availabilities(room_set.name, start=dt_start, end=dt_end, uom="Hour", user="*")
		starts = [get_datetime(slot["start"]) for slot in after if slot["status"] == "available"]
		self.assertEqual(len(starts), 9)
		self.assertNotIn(booked_start, starts)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_booking_a_resource_of_a_set_removes_the_set_whole_slot(self):
		room_set = self._make_set_resource(
			"_Test Set of rooms with whole slots #93", self.CALENDAR_3.name, [self.RESOURCE_2.name]
		)
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)
		self.assertEqual(len(get_availabilities(room_set.name, start=dt_start, end=dt_end, uom="Hour")), 1)

		booked_start = add_to_date(getdate(), days=4, hours=10)
		self.makeBookingWithAutocleanup(
			self.RESOURCE_2.name, booked_start, add_to_date(booked_start, hours=1)
		)

		self.assertEqual(get_availabilities(room_set.name, start=dt_start, end=dt_end, uom="Hour"), [])

	def test_periods_over_capacity_count_overlapping_places(self):
		def at(hour):
			return datetime(2030, 1, 1, hour)

		events = [
			{"starts_on": at(9), "ends_on": at(11)},
			{"starts_on": at(10), "ends_on": at(12)},
			{"starts_on": at(12), "ends_on": at(13)},
			{"starts_on": at(14), "ends_on": at(15), "doctype": "Subscription", "qty": 2},
		]
		self.assertEqual(get_periods_over_capacity(events, 0), [(at(9), at(13)), (at(14), at(15))])
		self.assertEqual(get_periods_over_capacity(events, 1), [(at(10), at(11)), (at(14), at(15))])
		self.assertEqual(get_periods_over_capacity(events, 2), [])

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_availabilities_exceptional_closing_opening(self):
		availabilities = get_availabilities(
			self.RESOURCE_2.name, start="2777-01-01", end="2777-01-02", uom="Hour"
		)
		self.assertEqual(len(availabilities), 10)  # 10 hours between 8:00-18:00, normal, before

		availabilities = get_availabilities(
			self.RESOURCE_2.name, start="2900-01-01", end="2900-01-02", uom="Hour"
		)
		self.assertEqual(len(availabilities), 0)  # 0 hours because of exceptional closing

		availabilities = get_availabilities(
			self.RESOURCE_2.name, start="2901-01-01", end="2901-01-02", uom="Hour"
		)
		self.assertEqual(len(availabilities), 2)  # 2 hours between 10:00-12:00, exceptional opening

		availabilities = get_availabilities(
			self.RESOURCE_2.name, start="2901-01-02", end="2902-01-03", uom="Hour"
		)
		# TODO: exceptional opening should follow the normal calendar
		self.assertEqual(len(availabilities), 24)
		# self.assertEqual(len(availabilities), 10)  # 10 hours between 08:00-18:00

		availabilities = get_availabilities(
			self.RESOURCE_2.name, start="2903-01-01", end="2903-01-02", uom="Hour"
		)
		self.assertEqual(len(availabilities), 0)  # 0 hours because of exceptional closing

		availabilities = get_availabilities(
			self.RESOURCE_2.name, start="4000-01-01", end="4000-01-02", uom="Hour"
		)
		self.assertEqual(len(availabilities), 10)  # 10 hours between 8:00-18:00, normal, after

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_booking_cancellation(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import (
			cancel_appointment,
			end_booking_now,
		)

		@contextmanager
		def rollbacker():
			frappe.db.savepoint("TestResourceBooking_test_booking_cancellation")
			frappe.set_user("test@example.com")
			yield
			frappe.set_user("Administrator")
			frappe.db.rollback(save_point="TestResourceBooking_test_booking_cancellation")

		past1 = add_to_date(getdate(), days=-4, hours=7)
		past2 = add_to_date(past1, hours=5)
		present1 = add_to_date(get_datetime(), hours=-3)
		present2 = add_to_date(get_datetime(), hours=3)
		future1 = add_to_date(getdate(), days=4, hours=7)
		future2 = add_to_date(future1, hours=5)

		frappe.set_user("Administrator")
		past = self.makeBookingWithAutocleanup(self.RESOURCE_1.name, past1, past2, user="test@example.com")
		present = self.makeBookingWithAutocleanup(
			self.RESOURCE_1.name, present1, present2, user="test@example.com"
		)
		future = self.makeBookingWithAutocleanup(
			self.RESOURCE_1.name, future1, future2, user="test@example.com"
		)

		with rollbacker():
			self.assertRaises(frappe.ValidationError, end_booking_now, past.name)
			end_booking_now(present.name)
			self.assertRaises(frappe.ValidationError, end_booking_now, future.name)

		with rollbacker():
			frappe.set_user("test2@example.com")
			self.assertRaises(frappe.PermissionError, end_booking_now, present.name)

		with BookingsTestSuite.change_settings(
			"Booking Settings", {"allow_event_cancellation": 0, "cancellation_delay": 0}
		):
			with rollbacker():
				self.assertRaises(frappe.ValidationError, cancel_appointment, past.name)
				self.assertRaises(frappe.ValidationError, cancel_appointment, present.name)
				self.assertRaises(frappe.ValidationError, cancel_appointment, future.name)

		with BookingsTestSuite.change_settings(
			"Booking Settings", {"allow_event_cancellation": 1, "cancellation_delay": 0}
		):
			with rollbacker():
				self.assertRaises(frappe.ValidationError, cancel_appointment, past.name)
				self.assertRaises(frappe.ValidationError, cancel_appointment, present.name)
				cancel_appointment(future.name)
			with rollbacker():
				frappe.set_user("test2@example.com")
				self.assertRaises(frappe.PermissionError, cancel_appointment, future.name)

		with BookingsTestSuite.change_settings(
			"Booking Settings", {"allow_event_cancellation": 1, "cancellation_delay": 9999999999999}
		):
			with rollbacker():
				self.assertRaises(frappe.ValidationError, cancel_appointment, past.name)
				self.assertRaises(frappe.ValidationError, cancel_appointment, present.name)
				self.assertRaises(frappe.ValidationError, cancel_appointment, future.name)

		frappe.set_user("Administrator")

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_booking_web_list(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import (
			get_bookings_list,
			get_bookings_list_for_map,
		)

		def check_results(user: str, n1: int, n2: int):
			frappe.set_user(user)
			res1 = get_bookings_list(
				"Resource Booking", "", {}, limit_start=0, limit_page_length=20, order_by=None
			)
			self.assertEqual(len(res1), n1)
			res2 = get_bookings_list_for_map(getdate(), add_to_date(getdate(), days=7))
			self.assertEqual(len(res2), n2)

		frappe.db.delete("Resource Booking", {})  # Clear all bookings
		check_results("Administrator", 0, 0)
		check_results("test@example.com", 0, 0)

		frappe.set_user("Administrator")
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, hours=5)
		# Can be seen in the web list, only by test@example.com
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end, user="test@example.com")
		# Cannot be seen in the web list
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end)

		check_results("Administrator", 0, 0)  # Even Administrator cannot see these results
		check_results("Guest", 0, 0)
		check_results("test@example.com", 1, 1)
		check_results("test2@example.com", 0, 0)

		frappe.set_user("Administrator")

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 1, "not_confirmed_bookings_block_slot": 0},
	)
	def test_unconfirmed_booking_does_not_reduce_availability_disabled(self):
		"""Test that 'Not confirmed' bookings don't reduce available slots when not_confirmed_bookings_block_slot=0"""

		dt_start = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_end = add_to_date(dt_start, hours=1)  # 9:00

		# Get initial booking count
		initial_count_data = get_booking_count(
			resource=self.RESOURCE_1.name, starts_on=dt_start, ends_on=dt_end
		)
		initial_remaining = initial_count_data["remaining"]

		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end, status="Not confirmed")

		# Get booking count after creating "Not confirmed" booking
		after_count_data = get_booking_count(
			resource=self.RESOURCE_1.name, starts_on=dt_start, ends_on=dt_end
		)
		after_remaining = after_count_data["remaining"]

		# With setting disabled, "Not confirmed" booking should NOT reduce availability
		self.assertEqual(initial_remaining, after_remaining)

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"minute_uom": "Minute", "enable_simultaneous_booking": 1, "not_confirmed_bookings_block_slot": 1},
	)
	def test_unconfirmed_booking_reduce_availability_enabled(self):
		"""Test that 'Not confirmed' bookings does reduce available slots when not_confirmed_bookings_block_slot=1"""

		dt_start = add_to_date(getdate(), days=1, hours=8, minutes=0)  # 8:00
		dt_end = add_to_date(dt_start, hours=1)  # 9:00

		# Get initial booking count
		initial_count_data = get_booking_count(
			resource=self.RESOURCE_1.name, starts_on=dt_start, ends_on=dt_end
		)
		initial_remaining = initial_count_data["remaining"]

		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end, status="Not confirmed")

		# Get booking count after creating "Not confirmed" booking
		after_count_data = get_booking_count(
			resource=self.RESOURCE_1.name, starts_on=dt_start, ends_on=dt_end
		)
		after_remaining = after_count_data["remaining"]

		# With setting disabled, "Not confirmed" booking should NOT reduce availability
		self.assertEqual(initial_remaining - 1, after_remaining)

	def _setup_credit_test(
		self,
		credit_type_label="Test Credit Type",
		credits_per_hour=10,
		initial_credits=20,
		customer=TEST_CUSTOMER,
	):
		from bookings.bookings.doctype.booking_credit.booking_credit import get_balance

		credit_type = frappe.get_doc(
			{
				"doctype": "Booking Credit Type",
				"label": credit_type_label,
				"credits": credits_per_hour,
				"uom": "Hour",
				"item": self.ITEM_BOOKABLE_1.name,
				"conversion_table": [
					{"booking_resource": self.RESOURCE_1.name, "uom": "Hour", "credits": credits_per_hour}
				],
			}
		)
		credit_type.insert(ignore_permissions=True)

		credit_doc = frappe.get_doc(
			{
				"doctype": "Booking Credit",
				"date": frappe.utils.nowdate(),
				"customer": customer,
				"booking_credit_type": credit_type.name,
				"quantity": initial_credits,
			}
		)
		credit_doc.insert(ignore_permissions=True)
		credit_doc.submit()

		# Verify initial balance
		initial_balance = get_balance(customer)
		self.assertEqual(initial_balance, {credit_type.name: initial_credits})

		return credit_type

	def _create_booking_with_credits(self, credit_type, duration_hours=1, customer=TEST_CUSTOMER):
		from bookings.bookings.doctype.booking_credit.booking_credit import get_balance
		from bookings.bookings.doctype.booking_credit_usage.booking_credit_usage import (
			add_booking_credit_usage,
		)

		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, hours=duration_hours)

		booking = self.makeBookingWithAutocleanup(
			self.RESOURCE_1.name, dt_start, dt_end, user=TEST_USER_1, deduct_booking_credits=1
		)
		booking.party_type = "Customer"
		booking.party_name = customer
		booking.save()

		add_booking_credit_usage(booking, None)

		# Calculate expected remaining balance
		credits_used = credit_type.credits * duration_hours
		expected_balance = (
			frappe.db.get_value(
				"Booking Credit", {"customer": customer, "booking_credit_type": credit_type.name}, "quantity"
			)
			- credits_used
		)

		# Verify credits were deducted
		balance = get_balance(customer)
		self.assertEqual(balance, {credit_type.name: expected_balance})

		return booking

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{
			"minute_uom": "Minute",
			"enable_simultaneous_booking": 1,
			"allow_event_cancellation": 1,
			"cancellation_delay": 0,
			"refund_credit": 1,
		},
	)
	def test_booking_cancellation_with_credit_refund(self):
		"""Test that credits are refunded when refund_credit setting is enabled"""
		from contextlib import contextmanager

		from bookings.bookings.doctype.booking_credit.booking_credit import get_balance
		from bookings.bookings.doctype.resource_booking.resource_booking import cancel_appointment

		@contextmanager
		def rollback_test():
			frappe.db.savepoint("test_booking_cancellation_with_credit_refund")
			frappe.set_user("Administrator")
			try:
				yield
			finally:
				frappe.set_user("Administrator")
				frappe.db.rollback(save_point="test_booking_cancellation_with_credit_refund")

		@contextmanager
		def user_context(user):
			old_user = frappe.session.user
			frappe.set_user(user)
			try:
				yield
			finally:
				frappe.set_user(old_user)

		with rollback_test():
			credit_type = self._setup_credit_test(credits_per_hour=10, initial_credits=20)
			booking = self._create_booking_with_credits(credit_type, duration_hours=1)

			with user_context(TEST_USER_1):
				cancel_appointment(booking.name)

			# Verify credits were refunded (back to initial 20)
			balance = get_balance(TEST_CUSTOMER)
			self.assertEqual(balance, {credit_type.name: 20})

			booking.reload()
			self.assertEqual(booking.status, "Cancelled")

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{
			"minute_uom": "Minute",
			"enable_simultaneous_booking": 1,
			"allow_event_cancellation": 1,
			"cancellation_delay": 0,
			"refund_credit": 0,
		},
	)
	def test_booking_cancellation_without_credit_refund(self):
		"""Test that credits are NOT refunded when refund_credit setting is disabled"""
		from contextlib import contextmanager

		from bookings.bookings.doctype.booking_credit.booking_credit import get_balance
		from bookings.bookings.doctype.resource_booking.resource_booking import cancel_appointment

		@contextmanager
		def rollback_test():
			frappe.db.savepoint("test_booking_cancellation_without_credit_refund")
			frappe.set_user("Administrator")
			try:
				yield
			finally:
				frappe.set_user("Administrator")
				frappe.db.rollback(save_point="test_booking_cancellation_without_credit_refund")

		@contextmanager
		def user_context(user):
			old_user = frappe.session.user
			frappe.set_user(user)
			try:
				yield
			finally:
				frappe.set_user(old_user)

		with rollback_test():
			credit_type = self._setup_credit_test(
				credit_type_label="Test Credit Type No Refund", credits_per_hour=10, initial_credits=20
			)
			booking = self._create_booking_with_credits(credit_type, duration_hours=1)

			with user_context(TEST_USER_1):
				cancel_appointment(booking.name)

			# Verify credits were NOT refunded (remains at 10 after deduction)
			balance = get_balance(TEST_CUSTOMER)
			self.assertEqual(balance, {credit_type.name: 10})

			booking.reload()
			self.assertEqual(booking.status, "Cancelled")

	def test_set_title_respects_field_visibility_and_portal_flag(self):
		dt_start = add_to_date(getdate(), days=1, hours=8, minutes=0)
		dt_end = add_to_date(dt_start, hours=1)

		booking = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": self.RESOURCE_1.name,
				"starts_on": dt_start,
				"ends_on": dt_end,
				"user": TEST_USER_1,
				"uom": "Hour",
			}
		)

		title_field = booking.meta.get_field("title")
		original_hidden = title_field.hidden

		booking.set_title()
		self.assertTrue(booking.title, "Title should be auto-generated when field is hidden (desk default)")

		try:
			booking.title = None
			title_field.hidden = 0

			booking.set_title()
			self.assertFalse(
				booking.title,
				"Desk bookings must keep manual title entry when field is visible",
			)

			booking.flags.from_portal = True
			booking.set_title()
			self.assertTrue(
				booking.title,
				"Portal bookings must auto-generate title even when field is visible",
			)
			self.assertIn(
				self.RESOURCE_1.name,
				booking.title or "",
				"Portal-generated title must include the resource name",
			)

			# Mirror the real portal insert: only `item` is passed, booking_resource
			# is linked later by the set_link_to_resource validate hook.
			portal_booking = frappe.get_doc(
				{
					"doctype": "Resource Booking",
					"item": self.ITEM_BOOKABLE_1.name,
					"starts_on": dt_start,
					"ends_on": dt_end,
					"user": TEST_USER_1,
					"uom": "Hour",
				}
			)
			portal_booking.flags.from_portal = True
			portal_booking.set_title()
			self.assertIn(
				self.RESOURCE_1.name,
				portal_booking.title or "",
				"Portal title must resolve booking_resource from item when not yet linked",
			)
		finally:
			title_field.hidden = original_hidden

	def test_portal_booking_takes_resource_color(self):
		# The portal knows the resource: the booking must get its colour.
		from bookings.ui.api_handlers.book import book_new_slot

		self.RESOURCE_1.db_set({"published": 1, "calendar_color": "#ff0000"})
		dt_start = add_to_date(getdate(), days=1, hours=8)
		with patch("bookings.ui.api_handlers.book.update_cart"):
			name = book_new_slot(
				web_item=self.RESOURCE_1.name,
				start=str(dt_start),
				end=str(add_to_date(dt_start, hours=1)),
				uom="Hour",
			)

		booking = frappe.get_doc("Resource Booking", name)
		self.addCleanup(booking.delete)
		self.assertEqual(booking.booking_resource, self.RESOURCE_1.name)
		self.assertEqual(booking.color, "#ff0000")

	def test_hour_slot_offered_in_non_aligned_free_window(self):
		"""Regression for dokos/bookings#121: a 14:30-16:00 gap must offer the 15:00-16:00 slot under UOM=Hour."""
		from bookings.bookings.doctype.resource_booking.resource_booking import (
			ResourceBookingAvailabilities,
		)

		av = ResourceBookingAvailabilities(
			resource=self.RESOURCE_1.name,
			start=getdate(),
			end=add_to_date(getdate(), days=1),
			uom="Hour",
		)

		dt_base = datetime.combine(getdate(), datetime.min.time())
		line = {
			"start": dt_base.replace(hour=8),
			"end": dt_base.replace(hour=18),
			"base_start": dt_base.replace(hour=8),
			"whole": False,
		}
		scheduled_items = [
			{
				"name": "_TestBlocker1",
				"starts_on": dt_base.replace(hour=8),
				"ends_on": dt_base.replace(hour=14, minute=30),
				"user": "Administrator",
				"status": "Confirmed",
			},
			{
				"name": "_TestBlocker2",
				"starts_on": dt_base.replace(hour=16),
				"ends_on": dt_base.replace(hour=18),
				"user": "Administrator",
				"status": "Confirmed",
			},
		]

		slots = list(av._get_all_slots(line, True, scheduled_items))
		starts = {s["starts_on"].strftime("%H:%M") for s in slots}
		self.assertIn(
			"15:00",
			starts,
			f"Expected 15:00 slot in the 14:30-16:00 gap, got: {sorted(starts)}",
		)

		for slot in slots:
			start, end = slot["starts_on"], slot["ends_on"]
			if start.time() >= get_time("14:30") and start.time() < get_time("16:00"):
				self.assertLessEqual(
					end,
					dt_base.replace(hour=16),
					f"Slot {start}-{end} overflows the 14:30-16:00 free window",
				)

	def test_bookings_ended_before_line_start_do_not_create_slots(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import (
			ResourceBookingAvailabilities,
		)

		av = ResourceBookingAvailabilities(
			resource=self.RESOURCE_1.name,
			start=getdate(),
			end=add_to_date(getdate(), days=1),
			uom="Hour",
		)

		dt_base = datetime.combine(getdate(), datetime.min.time())
		line = {
			"start": dt_base.replace(hour=14),
			"end": dt_base.replace(hour=18),
			"base_start": dt_base.replace(hour=8),
			"whole": False,
		}
		scheduled_items = [
			{
				"name": f"_TestPastBooking{hour}",
				"starts_on": dt_base.replace(hour=hour),
				"ends_on": dt_base.replace(hour=hour + 1),
				"user": "Administrator",
				"status": "Confirmed",
			}
			for hour in (8, 9, 10, 11)
		]

		for simultaneous_booking_allowed in (True, False):
			with self.subTest(simultaneous_booking_allowed=simultaneous_booking_allowed):
				slots = av._get_all_slots(line, simultaneous_booking_allowed, scheduled_items)
				self.assertEqual(
					[s["starts_on"].hour for s in slots],
					[14, 15, 16, 17],
				)

	def _make_resource_without_uom(self, label: str):
		# A resource has a bookable UOM only through its price rows; create one
		# with none so its derived sales_uom is empty.
		frappe.flags.no_uom_validation = True
		try:
			resource = frappe.new_doc("Booking Resource")
			resource.item_group = self.ITEM_BOOKABLE_1.item_group
			resource.label = label
			resource.simultaneous_bookings_allowed = 1
			resource.save()
		finally:
			frappe.flags.no_uom_validation = False
		return resource

	def test_resource_without_uom_is_omitted_from_planning(self):
		"""Resources with no priced UOM are skipped on the planning timeline,
		while priced resources are still returned."""
		resource = self._make_resource_without_uom("Resource without UOM - planning")

		planning_ids = {
			row["id"] for row in get_resource_ids_for_planning("Resource Booking", "booking_resource")
		}

		self.assertNotIn(resource.name, planning_ids)
		# RESOURCE_1 has a priced UOM via the fixtures, so it must still appear.
		self.assertIn(self.RESOURCE_1.name, planning_ids)


class TestResourceBookingWithSubscription(BaseTestWithSubscriptionForBookableItem):
	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_subscription_decreases_availability1(self):
		dt_sub_start = add_to_date(getdate(), days=2)
		subscription = self.makeSubscription(
			start_date=dt_sub_start,
			item=self.ITEM_SUB_1.name,
		)
		self.addCleanup(subscription.delete)

		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)

		availabilities = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities), 10)  # 10 hours between 8:00-18:00

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_subscription_decreases_availability2(self):
		dt_sub_start = add_to_date(getdate(), days=2)
		subscription1 = self.makeSubscription(
			start_date=dt_sub_start, item=self.ITEM_SUB_1.name, resource_booking=self.RESOURCE_1.name
		)
		subscription2 = self.makeSubscription(
			start_date=dt_sub_start, item=self.ITEM_SUB_1.name, resource_booking=self.RESOURCE_1.name
		)
		self.addCleanup(subscription1.delete)
		self.addCleanup(subscription2.delete)

		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)

		availabilities = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities), 0)

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{
			"minute_uom": "Minute",
			# NOTE: Disable simultaneous booking (so that only 1 subscription is needed to take all the booking slots)
			"enable_simultaneous_booking": 0,
		},
	)
	def test_successive_subscription_decreases_availability(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_mid = add_to_date(dt_start, days=1)
		dt_end = add_to_date(dt_start, days=2)

		subscription = self.makeSubscription(
			start_date=dt_mid, item=self.ITEM_SUB_1.name, resource_booking=self.RESOURCE_1.name
		)
		self.addCleanup(subscription.delete)

		availabilities1 = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_mid, uom="Hour")
		self.assertEqual(len(availabilities1), 10)  # 10 hours between 8:00-18:00

		availabilities2 = get_availabilities(self.RESOURCE_1.name, start=dt_mid, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities2), 0)  # subscription started

		availabilities_full = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities_full), 10)  # 10 hours of the first period

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{
			"minute_uom": "Minute",
			"enable_simultaneous_booking": 0,
		},
	)
	def test_cancelled_subscription(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)

		subscription = self.makeSubscription(
			start_date=dt_start, item=self.ITEM_SUB_1.name, resource_booking=self.RESOURCE_1.name
		)
		self.addCleanup(subscription.delete)

		availabilities1 = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities1), 0)  # The subscription is active

		subscription.cancel_subscription(cancellation_date=dt_start.date())

		availabilities2 = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities2), 10)  # The subscription was cancelled

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{
			"minute_uom": "Minute",
			"enable_simultaneous_booking": 0,
		},
	)
	def test_subscription_just_started_and_just_ended(self):
		dt_base = add_to_date(getdate(), days=4, hours=7)  # Reference
		dt_sub_start = add_to_date(dt_base, days=1)
		dt_sub_end = add_to_date(dt_base, days=2)
		dt_end = add_to_date(dt_base, days=3)

		def count_slots(start, end):
			return (end - start).days * 10  # 10 slots per day

		assert count_slots(dt_base, dt_end) == 30, "invariant failed: date difference is not correct"
		assert count_slots(dt_base, dt_sub_start) == 10, "invariant failed: date difference is not correct"
		assert count_slots(dt_sub_start, dt_sub_end) == 10, "invariant failed: date difference is not correct"
		assert count_slots(dt_sub_end, dt_end) == 10, "invariant failed: date difference is not correct"

		n_slots1 = count_slots(dt_base, dt_sub_start)
		availabilities1 = get_availabilities(
			self.RESOURCE_1.name, start=dt_base, end=dt_sub_start, uom="Hour"
		)
		self.assertEqual(len(availabilities1), n_slots1)  # subscription does not even exist

		subscription = self.makeSubscription(start_date=dt_sub_start, item=self.ITEM_SUB_1.name)
		self.addCleanup(subscription.delete)
		subscription.cancel_subscription(cancellation_date=dt_sub_end.date())

		self.assertEqual(
			len(get_availabilities(self.RESOURCE_1.name, start=dt_base, end=dt_sub_start, uom="Hour")),
			count_slots(dt_base, dt_sub_start),
		)  # subscription not started yet

		self.assertEqual(
			len(get_availabilities(self.RESOURCE_1.name, start=dt_sub_start, end=dt_sub_end, uom="Hour")),
			0,
		)  # subscription just started and ended

		self.assertEqual(
			len(get_availabilities(self.RESOURCE_1.name, start=dt_sub_end, end=dt_end, uom="Hour")),
			count_slots(dt_sub_end, dt_end),
		)  # subscription already ended

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 0}
	)
	def test_availability_with_non_booking_subscription(self):
		dt_sub_start = getdate()
		dt_start = add_to_date(dt_sub_start, days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)

		availabilities = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities), 10)  # 10 hours between 8:00-18:00

		subscription = self.makeSubscription(
			start_date=dt_sub_start, item=self.ITEM_SUB_1.name, resource_booking=False
		)
		self.addCleanup(subscription.delete)

		availabilities = get_availabilities(self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour")
		self.assertEqual(len(availabilities), 10)  # 10 hours between 8:00-18:00

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 0}
	)
	def test_availability_in_cart(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_book_start = add_to_date(dt_start, hours=5)  # 7 + 5 = 12
		dt_book_end = add_to_date(dt_book_start, hours=1)
		dt_end = add_to_date(dt_start, days=1)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 10)

		self.makeBookingWithAutocleanup(
			self.RESOURCE_1.name, dt_book_start, dt_book_end, TEST_USER_1, status="In cart"
		)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 9 + [1])

		for avail in availabilities:
			start = frappe.utils.get_datetime(avail["start"])
			end = frappe.utils.get_datetime(avail["end"])
			if start == dt_book_start and end == dt_book_end:
				self.assertEqual(avail["status"], "selected")
				self.assertEqual(avail["number"], 1)
			else:
				self.assertEqual(avail["status"], "available")
				self.assertEqual(avail["number"], 0)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_2
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 9)  # a spot is taken by TEST_USER_1

		for avail in availabilities:
			self.assertEqual(avail["status"], "available")
			self.assertEqual(avail["number"], 0)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 0}
	)
	def test_availability_for_specific_user(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_book_start = add_to_date(dt_start, hours=5)  # 7 + 5 = 12
		dt_book_end = add_to_date(dt_book_start, hours=1)
		dt_end = add_to_date(dt_start, days=1)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 10)

		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_book_start, dt_book_end, TEST_USER_1)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 9 + [1])

		for avail in availabilities:
			start = frappe.utils.get_datetime(avail["start"])
			end = frappe.utils.get_datetime(avail["end"])
			if start == dt_book_start and end == dt_book_end:
				self.assertEqual(avail["status"], "confirmed")
				self.assertEqual(avail["number"], 1)
			else:
				self.assertEqual(avail["status"], "available")
				self.assertEqual(avail["number"], 0)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_2
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 9)  # a spot is taken by TEST_USER_1

		for avail in availabilities:
			self.assertEqual(avail["status"], "available")
			self.assertEqual(avail["number"], 0)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 0}
	)
	def test_availability_for_specific_user_multiple_hours(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_book_start = add_to_date(dt_start, hours=5)  # 7 + 5 = 12
		dt_book_end = add_to_date(dt_book_start, hours=3)
		dt_end = add_to_date(dt_start, days=1)

		n_hours_taken = int((dt_book_end - dt_book_start).total_seconds() / 3600)
		self.assertEqual(n_hours_taken, 3, "invariant failed: date difference is not correct")

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 10)

		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_book_start, dt_book_end, TEST_USER_1)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(Counter(numbers), {0: 10 - n_hours_taken, 1: 1})

		for avail in availabilities:
			start = frappe.utils.get_datetime(avail["start"])
			end = frappe.utils.get_datetime(avail["end"])
			if start == dt_book_start and end == dt_book_end:
				self.assertEqual(avail["status"], "confirmed")
				self.assertEqual(avail["number"], 1)
			else:
				self.assertEqual(avail["status"], "available")
				self.assertEqual(avail["number"], 0)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_2
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * (10 - n_hours_taken))

		for avail in availabilities:
			self.assertEqual(avail["status"], "available")
			self.assertEqual(avail["number"], 0)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_availability_for_specific_user_with_simultaneous(self):
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_book_start = add_to_date(dt_start, hours=5)  # 7 + 5 = 12
		dt_book_end = add_to_date(dt_book_start, hours=1)
		dt_end = add_to_date(dt_start, days=1)

		n_hours_taken = int((dt_book_end - dt_book_start).total_seconds() / 3600)
		self.assertEqual(n_hours_taken, 1, "invariant failed: date difference is not correct")

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 10)

		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_book_start, dt_book_end, TEST_USER_1)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 4 + [1] + [0] * 5)  # 5 free before, 1 taken, 4 free after

		for avail in availabilities:
			start = frappe.utils.get_datetime(avail["start"])
			end = frappe.utils.get_datetime(avail["end"])
			if start == dt_book_start and end == dt_book_end:
				self.assertEqual(avail["status"], "confirmed")
				self.assertEqual(avail["number"], 1)
			else:
				self.assertEqual(avail["status"], "available")
				self.assertEqual(avail["number"], 0)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_2
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 10)

		for avail in availabilities:
			self.assertEqual(avail["status"], "available")
			self.assertEqual(avail["number"], 0)

		for _i in range(MAX_SIMULTANEOUS_BOOKINGS_1 - 1):
			self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_book_start, dt_book_end, TEST_USER_1)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_1
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(Counter(numbers), Counter({0: 9, 2: 1}))  # 9 free total, 1 taken twice

		for avail in availabilities:
			start = frappe.utils.get_datetime(avail["start"])
			end = frappe.utils.get_datetime(avail["end"])
			if start == dt_book_start and end == dt_book_end:
				self.assertEqual(avail["status"], "confirmed")
				self.assertEqual(avail["number"], 2)
			else:
				self.assertEqual(avail["status"], "available")
				self.assertEqual(avail["number"], 0)

		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=dt_end, uom="Hour", user=TEST_USER_2
		)
		numbers = list(map(itemgetter("number"), availabilities))
		self.assertEqual(numbers, [0] * 9)

		for avail in availabilities:
			self.assertEqual(avail["status"], "available")
			self.assertEqual(avail["number"], 0)


class TestBookingNotice(BaseTestWithBookableItem):
	"""Tests for the min/max advance-notice fields on Booking Availability (issue #19)."""

	PORTAL_USER = "booking-notice-portal@example.com"

	def setUp(self) -> None:
		super().setUp()
		if not frappe.db.exists("User", self.PORTAL_USER):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": self.PORTAL_USER,
					"first_name": "Portal",
					"user_type": "Website User",
					"send_welcome_email": 0,
				}
			).insert(ignore_permissions=True)

	def _get_portal_availabilities(self, start, end):
		with self.set_user(self.PORTAL_USER):
			return get_availabilities(self.RESOURCE_1.name, start=start, end=end, uom="Hour")

	def _make_booking(self, start, end):
		return frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": self.RESOURCE_1.name,
				"starts_on": start,
				"ends_on": end,
				"uom": "Hour",
				"status": "Confirmed",
				"party_type": "Customer",
				"party_name": TEST_CUSTOMER,
			}
		)

	def _insert_as_portal_user(self, booking):
		with self.set_user(self.PORTAL_USER):
			booking.insert(ignore_permissions=True)

	def _set_notice(self, min_notice_seconds=0, max_notice_seconds=0):
		self.CALENDAR_1.minimum_notice = min_notice_seconds
		self.CALENDAR_1.maximum_notice = max_notice_seconds
		self.CALENDAR_1.save()
		frappe.clear_cache(doctype="Booking Availability")

	def _seconds(self, hours=0, days=0):
		return hours * 3600 + days * 24 * 3600

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_unset_notice_is_no_restriction(self):
		# Default (no notice set) — baseline from test_availability_in_the_future: 10 slots in a full day.
		dt_start = add_to_date(getdate(), days=4, hours=7)
		dt_end = add_to_date(dt_start, days=1)

		self._set_notice(0, 0)
		self.assertEqual(len(self._get_portal_availabilities(dt_start, dt_end)), 10)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_minimum_notice_hides_too_soon_slots(self):
		# 48h notice on a window of today + 1 day => no slots should be returned.
		dt_start = getdate()
		dt_end = add_to_date(dt_start, days=1)

		self._set_notice(min_notice_seconds=self._seconds(hours=48))
		self.assertEqual(len(self._get_portal_availabilities(dt_start, dt_end)), 0)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_maximum_notice_hides_too_far_slots(self):
		# 3-day max notice on a window of 7 days starting today => only slots within ~3 days of now.
		dt_start = getdate()
		dt_end = add_to_date(dt_start, days=7)

		self._set_notice(max_notice_seconds=self._seconds(days=3))
		availabilities = self._get_portal_availabilities(dt_start, dt_end)

		max_start = add_to_date(get_datetime(), seconds=self._seconds(days=3))
		self.assertTrue(availabilities, "expected at least one slot within the max-notice window")
		for a in availabilities:
			self.assertLessEqual(get_datetime(a["start"]), max_start)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_validate_rejects_booking_before_minimum_notice(self):
		self._set_notice(min_notice_seconds=self._seconds(hours=4))

		start = add_to_date(get_datetime(), hours=2)
		booking = self._make_booking(start, add_to_date(start, hours=1))
		with self.assertRaisesRegex(frappe.ValidationError, "minimum notice"):
			self._insert_as_portal_user(booking)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_validate_rejects_booking_after_maximum_notice(self):
		self._set_notice(max_notice_seconds=self._seconds(days=3))

		start = add_to_date(get_datetime(), days=5)
		# Keep start on the same weekday as the allowed window (all days open in CALENDAR_1).
		start = start.replace(hour=10, minute=0, second=0, microsecond=0)
		booking = self._make_booking(start, add_to_date(start, hours=1))
		with self.assertRaisesRegex(frappe.ValidationError, "in advance"):
			self._insert_as_portal_user(booking)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_system_user_ignores_notice(self):
		self._set_notice(min_notice_seconds=self._seconds(hours=48), max_notice_seconds=self._seconds(days=3))

		dt_start = getdate()
		availabilities = get_availabilities(
			self.RESOURCE_1.name, start=dt_start, end=add_to_date(dt_start, days=7), uom="Hour"
		)
		self.assertTrue(
			any(get_datetime(a["start"]) < add_to_date(get_datetime(), hours=48) for a in availabilities)
		)
		self.assertTrue(
			any(get_datetime(a["start"]) > add_to_date(get_datetime(), days=3) for a in availabilities)
		)

		start = add_to_date(get_datetime(), hours=2)
		self._make_booking(start, add_to_date(start, hours=1)).insert()

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_started_slot_stays_bookable_without_notice(self):
		today = getdate()
		self.CALENDAR_1.append(
			"exceptions",
			{
				"type": "Add",
				"start_date": today,
				"end_date": today,
				"start_time": "06:00:00",
				"end_time": "07:00:00",
			},
		)
		self._set_notice(0, 0)
		noon_half = datetime.combine(today, datetime.min.time()).replace(hour=12, minute=30)

		with (
			patch(
				"bookings.bookings.doctype.resource_booking.resource_booking.now_datetime",
				return_value=noon_half,
			),
			self.set_user(self.PORTAL_USER),
		):
			whole_day = get_availabilities(
				self.RESOURCE_3.name, start=today, end=add_to_date(today, days=1), uom="Hour"
			)
			hourly = get_availabilities(
				self.RESOURCE_1.name, start=today, end=add_to_date(today, days=1), uom="Hour"
			)

		self.assertEqual([get_datetime(s["end"]).hour for s in whole_day], [18])
		self.assertEqual([get_datetime(s["start"]).hour for s in hourly], [12, 13, 14, 15, 16, 17])

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"minute_uom": "Minute", "enable_simultaneous_booking": 1}
	)
	def test_minimum_notice_applies_to_plus_exception(self):
		# Availability "+" exceptions add slots outside the regular schedule; make sure
		# they still respect the minimum notice window.
		self.CALENDAR_1.minimum_notice = self._seconds(hours=4)
		soon = add_to_date(get_datetime(), hours=1)
		self.CALENDAR_1.append(
			"exceptions",
			{
				"type": "Add",
				"start_date": soon.date(),
				"end_date": soon.date(),
				"start_time": f"{soon.hour:02d}:00:00",
				"end_time": f"{(soon.hour + 1) % 24:02d}:00:00",
			},
		)
		self.CALENDAR_1.save()
		frappe.clear_cache(doctype="Booking Availability")

		dt_start = getdate()
		dt_end = add_to_date(dt_start, days=1)
		availabilities = self._get_portal_availabilities(dt_start, dt_end)
		min_start = add_to_date(get_datetime(), hours=4)
		for a in availabilities:
			self.assertGreaterEqual(get_datetime(a["start"]), min_start)


class TestAvailability(BookingsTestSuite):
	def setUp(self) -> None:
		make_test_records_for_doctype("Resource Booking", force=True)
		setup_booking_settings()

		self.itm = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "TestAvailability",
				"item_group": frappe.get_value("Item Group", [("parent_item_group", "=", "")]),
				"sales_uom": "Hour",
				"is_stock_item": 0,
			}
		).save()

		self.cal1 = frappe.get_doc(
			{
				"doctype": "Booking Availability",
				"title": "cal1",
				"uom": self.itm.sales_uom,
				"item": self.itm.name,
				"slots": [{"day": "Monday", "start_time": "08:00:00", "end_time": "18:00:00"}],
			}
		).save()

		self.cal2 = frappe.get_doc(
			{
				"doctype": "Booking Availability",
				"title": "cal2",
				"slots": [{"day": "Monday", "start_time": "08:00:00", "end_time": "18:00:00"}],
			}
		).save()

		self.cal3 = frappe.get_doc(
			{
				"doctype": "Booking Availability",
				"title": "cal3",
				"slots": [{"day": "Monday", "start_time": "08:00:00", "end_time": "18:00:00"}],
			}
		).save()

		self.cal4 = frappe.get_doc(
			{
				"doctype": "Booking Availability",
				"title": "cal4",
				"slots": [{"day": "Monday", "start_time": "08:00:00", "end_time": "18:00:00"}],
			}
		).save()

		self.res = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "TestAvailability",
				"item": self.itm.name,
				"item_group": self.itm.item_group,
				"simultaneous_bookings_allowed": MAX_SIMULTANEOUS_BOOKINGS_1,
			}
		)

		self.res.append("prices", {"rate": 10.0, "uom": "Hour", "availability": self.cal1.name})

		self.res.append("prices", {"rate": 50.0, "uom": "Half-day", "availability": self.cal2.name})

		self.res.append("prices", {"rate": 100.0, "uom": "Day", "availability": self.cal3.name})

		self.res.append("prices", {"rate": 600.0, "uom": "Month", "availability": self.cal4.name})
		self.res.save()

		return super().setUp()

	def tearDown(self) -> None:
		frappe.clear_cache(doctype="Booking Settings")
		return super().tearDown()

	def test_item_calendar_order(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import get_availability

		def check(expected, booking_resource, uom):
			actual = get_availability(booking_resource, uom)["name"]
			try:
				self.assertEqual(actual, expected)
			except AssertionError as exc:
				raise AssertionError(f"({booking_resource=}, {uom=}) -> {actual} ({expected=})") from exc

		check("cal1", self.res.name, "Hour")
		check("cal2", self.res.name, "Half-day")
		check("cal3", self.res.name, "Day")
		check("cal4", self.res.name, "Month")


class TestOffsetLinkedBookings(BaseTestWithBookableItem):
	"""The "Offset bookings" action raised when an Event is moved.

	Regression: the action pointed at `erpnext.venue...`, a module path that no longer
	exists, and the target was neither whitelisted nor callable with the arguments the
	action sends — so the button could never do anything.
	"""

	def _make_event(self, starts_on):
		return frappe.get_doc(
			{
				"doctype": "Event",
				"subject": f"_Test Offset Event {frappe.generate_hash(length=6)}",
				"starts_on": starts_on,
				"event_type": "Private",
			}
		).insert(ignore_permissions=True)

	def test_action_target_is_whitelisted_and_resolvable(self):
		method = "bookings.bookings.doctype.resource_booking.resource_booking.offset_linked_bookings"
		self.assertIs(frappe.get_attr(method), offset_linked_bookings)
		self.assertIn(offset_linked_bookings, frappe.whitelisted)

	def test_action_declared_by_move_booking_with_event_matches_the_signature(self):
		"""The `args` the action sends must be the parameters the method accepts."""
		import inspect

		dt_start = get_datetime("2026-06-24 09:00:00")
		event = self._make_event(dt_start)
		booking = self.makeBookingWithAutocleanup(
			self.RESOURCE_1.name, dt_start, add_to_date(dt_start, hours=1)
		)
		booking.db_set("event", event.name)

		# Go through a real save: `move_booking_with_event` compares against
		# `get_doc_before_save()`, which only exists inside the save cycle.
		messages = []
		with patch.object(frappe, "msgprint", side_effect=lambda *a, **kw: messages.append(kw)):
			event.starts_on = add_to_date(dt_start, days=3)
			event.save()

		actions = [m["primary_action"] for m in messages if m.get("primary_action")]
		self.assertEqual(len(actions), 1, f"expected one offset prompt, got messages: {messages}")
		action = actions[0]
		self.assertEqual(
			action["server_action"],
			"bookings.bookings.doctype.resource_booking.resource_booking.offset_linked_bookings",
		)
		parameters = inspect.signature(offset_linked_bookings).parameters
		for arg in action["args"]:
			self.assertIn(arg, parameters)

	def test_bookings_are_shifted_by_the_offset(self):
		dt_start = get_datetime("2026-06-24 09:00:00")
		dt_end = add_to_date(dt_start, hours=1)
		event = self._make_event(dt_start)
		booking = self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end)
		booking.db_set("event", event.name)

		offset_linked_bookings(event=event.name, offset=3)

		booking.reload()
		self.assertEqual(booking.starts_on, add_to_date(dt_start, days=3))
		self.assertEqual(booking.ends_on, add_to_date(dt_end, days=3))

	def test_unknown_event_is_a_no_op(self):
		self.assertIsNone(offset_linked_bookings(event=None, offset=3))


class TestMakeTransactions(BaseTestWithBookableItem):
	"""Tests for creating transactions (Quotation, Sales Order, Sales Invoice) from Resource Bookings."""

	def _make_booking(self, days=4):
		dt_start = add_to_date(getdate(), days=days, hours=9)
		dt_end = add_to_date(dt_start, hours=2)
		booking = self.makeBookingWithAutocleanup(self.RESOURCE_1.name, dt_start, dt_end, user=TEST_USER_1)
		booking.party_type = "Customer"
		booking.party_name = TEST_CUSTOMER
		booking.save()
		return booking

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_make_quotation(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import make_quotation

		booking = self._make_booking()
		quotation = make_quotation(booking.name)
		self.addCleanup(quotation.delete)

		self.assertEqual(quotation.doctype, "Quotation")
		self.assertEqual(quotation.quotation_to, "Customer")
		self.assertEqual(quotation.party_name, TEST_CUSTOMER)
		self.assertEqual(len(quotation.items), 1)
		self.assertEqual(quotation.items[0].item_code, self.ITEM_BOOKABLE_1.name)
		self.assertEqual(quotation.items[0].resource_booking, booking.name)
		self.assertGreater(quotation.items[0].qty, 0)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_make_sales_order(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import make_sales_order

		booking = self._make_booking()
		sales_order = make_sales_order(booking.name)
		self.addCleanup(sales_order.delete)

		self.assertEqual(sales_order.doctype, "Sales Order")
		self.assertEqual(sales_order.customer, TEST_CUSTOMER)
		self.assertEqual(len(sales_order.items), 1)
		self.assertEqual(sales_order.items[0].item_code, self.ITEM_BOOKABLE_1.name)
		self.assertEqual(sales_order.items[0].resource_booking, booking.name)
		self.assertGreater(sales_order.items[0].qty, 0)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_make_sales_invoice(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import make_sales_invoice

		booking = self._make_booking()
		sales_invoice = make_sales_invoice(booking.name)
		self.addCleanup(sales_invoice.delete)

		self.assertEqual(sales_invoice.doctype, "Sales Invoice")
		self.assertEqual(sales_invoice.customer, TEST_CUSTOMER)
		self.assertEqual(len(sales_invoice.items), 1)
		self.assertEqual(sales_invoice.items[0].item_code, self.ITEM_BOOKABLE_1.name)
		self.assertEqual(sales_invoice.items[0].resource_booking, booking.name)
		self.assertGreater(sales_invoice.items[0].qty, 0)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_make_transactions_from_several_bookings(self):
		"""The list view maps several bookings on one document: each call gets the previous result."""
		from frappe.model.mapper import map_docs

		bookings = [self._make_booking(days=4), self._make_booking(days=5)]
		booking_names = [booking.name for booking in bookings]

		for doctype, method, party_field in [
			("Quotation", "make_quotation", "party_name"),
			("Sales Order", "make_sales_order", "customer"),
			("Sales Invoice", "make_sales_invoice", "customer"),
		]:
			with self.subTest(doctype=doctype):
				target = map_docs(
					method=f"bookings.bookings.doctype.resource_booking.resource_booking.{method}",
					source_names=frappe.as_json(booking_names),
					target_doc=frappe.as_json({"doctype": doctype, "company": get_default_company()}),
				)

				self.assertEqual(target.get(party_field), TEST_CUSTOMER)
				self.assertCountEqual([item.resource_booking for item in target.items], booking_names)


class TestGoogleCalendarSync(BaseTestWithBookableItem):
	"""Verify that Google Calendar pull sync uses Booking Resource, not Item."""

	def setUp(self):
		super().setUp()
		google_settings = frappe.get_single("Google Settings")
		google_settings.enable = 1
		google_settings.client_id = "_test_client_id"
		google_settings.client_secret = "_test_client_secret"
		google_settings.save()

		self.GCAL = frappe.get_doc(
			{
				"doctype": "Google Calendar",
				"calendar_name": "_Test GCal for Resource Booking",
				"reference_document": "Resource Booking",
				"user": TEST_USER_1,
				"google_calendar_id": "_test_gcal_rb@group.calendar.google.com",
				"enable": 0,
			}
		)
		self.GCAL.insert(ignore_if_duplicate=True)

		# Link the Booking Resource to the Google Calendar
		frappe.db.set_value("Booking Resource", self.RESOURCE_1.name, "google_calendar", self.GCAL.name)

	def tearDown(self):
		frappe.db.set_value("Booking Resource", self.RESOURCE_1.name, "google_calendar", "")
		frappe.delete_doc("Google Calendar", self.GCAL.name, force=True)
		google_settings = frappe.get_single("Google Settings")
		google_settings.enable = 0
		google_settings.client_id = ""
		google_settings.client_secret = ""
		google_settings.save()
		super().tearDown()

	def test_get_calendar_resource_returns_booking_resource(self):
		result = get_calendar_resource(self.GCAL)
		self.assertIsNotNone(result, "get_calendar_resource should find the linked Booking Resource")
		resource_name, _calendar_color = result
		self.assertEqual(resource_name, self.RESOURCE_1.name)

	def test_insert_event_sets_booking_resource(self):
		event = {
			"id": "_test_gcal_event_insert_001",
			"summary": "Test meeting",
			"description": "Test notes",
			"start": {"dateTime": "2026-04-01T10:00:00+02:00", "timeZone": "Europe/Paris"},
			"end": {"dateTime": "2026-04-01T11:00:00+02:00", "timeZone": "Europe/Paris"},
		}
		ResourceBookingGCalSync().pull_insert(self.GCAL, event)

		booking = frappe.get_doc("Resource Booking", {"google_calendar_event_id": event["id"]})
		self.assertEqual(booking.booking_resource, self.RESOURCE_1.name)
		self.assertTrue(booking.sync_with_google_calendar)
		self.addCleanup(lambda: frappe.db.delete("Resource Booking", {"name": booking.name}))

	def test_update_event_sets_booking_resource(self):
		event_id = "_test_gcal_event_update_001"
		booking = self.makeBooking(
			self.RESOURCE_1.name,
			datetime(2026, 4, 2, 10, 0),
			datetime(2026, 4, 2, 11, 0),
		)
		booking.flags.pulled_from_google_calendar = True
		booking.sync_with_google_calendar = 1
		booking.google_calendar = self.GCAL.name
		booking.google_calendar_id = self.GCAL.google_calendar_id
		booking.google_calendar_event_id = event_id
		booking.save()
		self.addCleanup(lambda: frappe.db.delete("Resource Booking", {"name": booking.name}))

		event = {
			"id": event_id,
			"summary": "Updated meeting title",
			"description": "Updated notes",
			"start": {"dateTime": "2026-04-02T14:00:00+02:00", "timeZone": "Europe/Paris"},
			"end": {"dateTime": "2026-04-02T15:00:00+02:00", "timeZone": "Europe/Paris"},
		}
		ResourceBookingGCalSync().pull_update(self.GCAL, event)

		booking.reload()
		self.assertEqual(booking.booking_resource, self.RESOURCE_1.name)
		self.assertEqual(booking.title, "Updated meeting title")

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"enable_simultaneous_booking": 1, "no_overlap_per_item": 1}
	)
	def test_pull_allows_overbooking(self):
		sync = ResourceBookingGCalSync()
		event = {
			"id": "_test_gcal_overbooking",
			"summary": "Test meeting",
			"start": {"dateTime": "2026-04-03T10:00:00+02:00", "timeZone": "Europe/Paris"},
			"end": {"dateTime": "2026-04-03T11:00:00+02:00", "timeZone": "Europe/Paris"},
		}
		# Fill the exact slot the sync will use, regardless of the site's timezone.
		start, end = (get_datetime(value) for value in sync.parse_gcal_datetimes(event))
		for _ in range(MAX_SIMULTANEOUS_BOOKINGS_1):
			self.makeBookingWithAutocleanup(self.RESOURCE_1.name, start, end)

		# A manual booking confirms that the capacity limit is enforced.
		with self.assertRaises(ExceptionTooManyBookings):
			self.makeBooking(self.RESOURCE_1.name, start, end)

		# The same slot must accept an event imported from Google.
		sync.pull_insert(self.GCAL, event)
		booking = frappe.get_doc("Resource Booking", {"google_calendar_event_id": event["id"]})
		self.addCleanup(frappe.db.delete, "Resource Booking", {"name": booking.name})
		self.assertEqual(booking.starts_on, start)

		# Move the start within the full slot to exercise the update path too.
		event["start"]["dateTime"] = "2026-04-03T10:30:00+02:00"
		sync.pull_update(self.GCAL, event)
		self.assertEqual(booking.reload().starts_on, add_to_date(start, minutes=30))

	def make_google_series(self, first_start):
		series = self.makeBookingWithAutocleanup(
			self.RESOURCE_1.name, first_start, add_to_date(first_start, hours=1)
		)
		series.db_set(
			{
				"repeat_this_event": 1,
				"rrule": "RRULE:FREQ=WEEKLY",
				"google_calendar_event_id": "_test_gcal_series",
			}
		)
		return series

	def get_series_starts(self, series, start, end):
		return [
			get_datetime(event.get("starts_on"))
			for event in _get_events(start, end, resource=self.RESOURCE_1.name)
			if event.get("name") == series.name
		]

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"enable_simultaneous_booking": 1, "no_overlap_per_item": 1}
	)
	def test_occurrence_deleted_in_google_frees_its_slot(self):
		self.assert_deleted_occurrence_frees_its_slot(days_into_series=7)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"enable_simultaneous_booking": 1, "no_overlap_per_item": 1}
	)
	def test_first_occurrence_deleted_in_google_frees_its_slot(self):
		self.assert_deleted_occurrence_frees_its_slot(days_into_series=0)

	def assert_deleted_occurrence_frees_its_slot(self, days_into_series):
		sync = ResourceBookingGCalSync()
		cancelled = {
			"id": "_test_gcal_series_20261109T090000Z",
			"status": "cancelled",
			"recurringEventId": "_test_gcal_series",
			"originalStartTime": {"dateTime": "2026-11-09T10:00:00+01:00", "timeZone": "Europe/Paris"},
		}
		occurrence = get_datetime(sync.parse_gcal_original_start(cancelled))
		occurrence_end = add_to_date(occurrence, hours=1)
		series = self.make_google_series(add_days(occurrence, -days_into_series))
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, occurrence, occurrence_end)

		sync.pull_delete(self.GCAL, cancelled)

		self.assertEqual(self.get_series_starts(series, occurrence, occurrence_end), [])
		# The series no longer holds a place, so the slot takes a second booking.
		self.makeBookingWithAutocleanup(self.RESOURCE_1.name, occurrence, occurrence_end)

	def test_occurrence_edited_in_google_replaces_its_series_slot(self):
		sync = ResourceBookingGCalSync()
		edited = {
			"id": "_test_gcal_series_20261116T090000Z",
			"status": "confirmed",
			"summary": "Moved meeting",
			"recurringEventId": "_test_gcal_series",
			"originalStartTime": {"dateTime": "2026-11-16T10:00:00+01:00", "timeZone": "Europe/Paris"},
			"start": {"dateTime": "2026-11-17T10:00:00+01:00", "timeZone": "Europe/Paris"},
			"end": {"dateTime": "2026-11-17T11:00:00+01:00", "timeZone": "Europe/Paris"},
		}
		occurrence = get_datetime(sync.parse_gcal_original_start(edited))
		series = self.make_google_series(add_days(occurrence, -7))

		sync.pull_insert(self.GCAL, edited)
		moved = frappe.get_doc("Resource Booking", {"google_calendar_event_id": edited["id"]})
		self.addCleanup(frappe.db.delete, "Resource Booking", {"name": moved.name})

		self.assertEqual(self.get_series_starts(series, occurrence, add_days(occurrence, 1)), [])
		self.assertEqual(
			self.get_series_starts(series, add_days(occurrence, 7), add_days(occurrence, 8)),
			[add_days(occurrence, 7)],
		)


def setup_booking_settings():
	# Add missing UOM
	frappe.new_doc("UOM", uom_name="Half-day").insert(ignore_if_duplicate=True)

	# Add conversion factors to Booking Settings
	booking_settings: "BookingSettings" = frappe.get_single("Booking Settings")  # type: ignore
	booking_settings.minute_uom = "Minute"
	booking_settings.month_uom = "Month"
	booking_settings.venue_units_of_measure = []
	booking_settings.enable_simultaneous_booking = 1
	booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Hour", "duration": 3600})
	booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Half-day", "duration": 3 * 3600})
	booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Day", "duration": 7 * 3600})
	booking_settings.save()
