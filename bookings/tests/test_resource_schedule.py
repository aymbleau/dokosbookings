# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe

from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.resource import get_resource, get_schedule

if TYPE_CHECKING:
	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource
	from bookings.bookings.doctype.booking_settings.booking_settings import BookingSettings

WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday"]


class TestResourceSchedule(BookingsTestSuite):
	def setUp(self) -> None:
		# Skip automatic test record loading (ERPNext fixture cascade).
		frappe.local.test_objects.setdefault("Booking Resource", [])
		super().setUp()
		self._setup_booking_settings()

		self.half_day = self._make_calendar(
			"_Test Schedule Half-day",
			[(day, "08:00:00", "12:00:00") for day in [*WEEK, "Friday"]]
			+ [(day, "13:00:00", "17:00:00") for day in WEEK],
		)
		self.full_day = self._make_calendar(
			"_Test Schedule Day", [(day, "08:00:00", "17:00:00") for day in WEEK]
		)

	def tearDown(self) -> None:
		frappe.db.rollback()
		return super().tearDown()

	def _setup_booking_settings(self):
		frappe.new_doc("UOM", uom_name="Half-day").insert(ignore_if_duplicate=True)

		booking_settings: "BookingSettings" = frappe.get_single("Booking Settings")  # type: ignore
		booking_settings.minute_uom = "Minute"
		booking_settings.venue_units_of_measure = []
		booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Hour", "duration": 3600})
		booking_settings.append(
			"venue_units_of_measure", {"unit_of_measure": "Half-day", "duration": 4 * 3600}
		)
		booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Day", "duration": 9 * 3600})
		booking_settings.save()

	def _make_calendar(self, title, slots) -> str:
		return (
			frappe.get_doc(
				{
					"doctype": "Booking Availability",
					"title": title,
					"slots": [
						{"day": day, "start_time": start, "end_time": end} for day, start, end in slots
					],
				}
			)
			.insert()
			.name
		)

	def _make_resource(self, label, prices, published=1) -> "BookingResource":
		resource: "BookingResource" = frappe.new_doc("Booking Resource")  # type: ignore
		resource.disabled = 0
		resource.item_group = "Services"
		resource.label = label
		resource.published = published
		resource.simultaneous_bookings_allowed = 1
		for price in prices:
			resource.append("prices", price)
		resource.save()
		return resource

	@BookingsTestSuite.change_settings("Booking Settings", {"cart_price_list": "Standard Selling"})
	def test_one_group_per_calendar_in_price_order(self):
		resource = self._make_resource(
			"_Test Schedule Two Calendars",
			[
				{"uom": "Day", "rate": 216, "availability": self.full_day},
				{"uom": "Half-day", "rate": 120, "availability": self.half_day},
			],
		)

		self.assertEqual(
			get_schedule(resource.route),
			[
				{
					"uoms": ["Half-day"],
					"target_type": "Minute",
					"rows": [
						{"days": "Monday – Thursday", "ranges": ["08:00–12:00", "13:00–17:00"]},
						{"days": "Friday", "ranges": ["08:00–12:00"]},
					],
				},
				{
					"uoms": ["Day"],
					"target_type": "Minute",
					"rows": [{"days": "Monday – Thursday", "ranges": ["08:00–17:00"]}],
				},
			],
		)
		self.assertEqual(get_resource(resource.route)["schedule"], get_schedule(resource.route))

	@BookingsTestSuite.change_settings("Booking Settings", {"cart_price_list": "Standard Selling"})
	def test_prices_on_same_calendar_share_a_group(self):
		resource = self._make_resource(
			"_Test Schedule Shared Calendar",
			[
				{"uom": "Hour", "rate": 30, "availability": self.full_day},
				{"uom": "Day", "rate": 216, "availability": self.full_day},
			],
		)

		schedule = get_schedule(resource.route)

		self.assertEqual(len(schedule), 1)
		self.assertEqual(schedule[0]["uoms"], ["Hour", "Day"])

	@BookingsTestSuite.change_settings("Booking Settings", {"cart_price_list": "Standard Selling"})
	def test_calendars_with_same_hours_share_a_group(self):
		twin = self._make_calendar("_Test Schedule Day Twin", [(day, "08:00:00", "17:00:00") for day in WEEK])
		resource = self._make_resource(
			"_Test Schedule Twin Calendars",
			[
				{"uom": "Hour", "rate": 30, "availability": twin},
				{"uom": "Day", "rate": 216, "availability": self.full_day},
			],
		)

		schedule = get_schedule(resource.route)

		self.assertEqual(len(schedule), 1)
		self.assertEqual(schedule[0]["uoms"], ["Hour", "Day"])

	@BookingsTestSuite.change_settings("Booking Settings", {"cart_price_list": "Standard Selling"})
	def test_non_consecutive_days_are_not_collapsed(self):
		calendar = self._make_calendar(
			"_Test Schedule Gap",
			[(day, "09:00:00", "18:00:00") for day in ["Monday", "Tuesday", "Thursday"]],
		)
		resource = self._make_resource(
			"_Test Schedule Gap", [{"uom": "Hour", "rate": 30, "availability": calendar}]
		)

		self.assertEqual(
			get_schedule(resource.route)[0]["rows"],
			[
				{"days": "Monday – Tuesday", "ranges": ["09:00–18:00"]},
				{"days": "Thursday", "ranges": ["09:00–18:00"]},
			],
		)

	@BookingsTestSuite.change_settings("Booking Settings", {"cart_price_list": "Standard Selling"})
	def test_price_from_another_price_list_is_ignored(self):
		other_price_list = frappe.get_doc(
			{
				"doctype": "Price List",
				"price_list_name": "_Test Schedule Other List",
				"currency": "EUR",
				"buying": 1,
				"selling": 0,
			}
		).insert(ignore_if_duplicate=True)
		resource = self._make_resource(
			"_Test Schedule Price List",
			[
				{"uom": "Day", "rate": 216, "price_list": "Standard Selling", "availability": self.full_day},
				{
					"uom": "Half-day",
					"rate": 120,
					"price_list": other_price_list.name,
					"availability": self.half_day,
				},
			],
		)

		schedule = get_schedule(resource.route)

		self.assertEqual([group["uoms"] for group in schedule], [["Day"]])

	@BookingsTestSuite.change_settings("Booking Settings", {"cart_price_list": "Standard Selling"})
	def test_no_schedule_without_calendar_or_when_unpublished(self):
		without_calendar = self._make_resource("_Test Schedule No Calendar", [{"uom": "Hour", "rate": 30}])
		unpublished = self._make_resource(
			"_Test Schedule Unpublished",
			[{"uom": "Day", "rate": 216, "availability": self.full_day}],
			published=0,
		)

		self.assertEqual(get_schedule(without_calendar.route), [])
		self.assertEqual(get_schedule(unpublished.name), [])
