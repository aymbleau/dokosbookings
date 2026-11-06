# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_to_date, getdate

from bookings.bookings.doctype.resource_booking.resource_booking import get_events_for_calendar
from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.booking import get_events_for_portal_calendar

PORTAL_USER = "unconfirmed-visibility@example.com"


class TestUnconfirmedBookingVisibility(BookingsTestSuite):
	def setUp(self):
		super().setUp()

		item_group = frappe.get_value("Item Group", {"parent_item_group": ""})
		self.resource = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "_Test Unconfirmed Visibility Resource",
				"item_group": item_group,
				"simultaneous_bookings_allowed": 1,
				"disabled": 0,
			}
		).insert(ignore_if_duplicate=True)

		self.booking_start = add_to_date(getdate(), days=1, hours=10)
		self.booking = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": self.resource.name,
				"starts_on": self.booking_start,
				"ends_on": add_to_date(self.booking_start, hours=1),
				"status": "Not confirmed",
				"user": frappe.session.user,
			}
		).insert(ignore_permissions=True)

		self.window_start = add_to_date(self.booking_start, days=-1)
		self.window_end = add_to_date(self.booking_start, days=2)

	def tearDown(self):
		frappe.set_user("Administrator")
		self.booking.delete(ignore_permissions=True)
		self.resource.delete()
		super().tearDown()

	def desk_event_names(self):
		events = get_events_for_calendar(
			"Resource Booking", self.window_start, self.window_end, field_map={"start": "starts_on"}
		)
		return [e["name"] for e in events]

	def portal_event_names(self):
		events = get_events_for_portal_calendar(self.window_start.isoformat(), self.window_end.isoformat())
		return [e["id"] for e in events]

	@BookingsTestSuite.change_settings("Booking Settings", {"not_confirmed_bookings_block_slot": 0})
	def test_desk_shows_unconfirmed_booking_that_does_not_block_its_slot(self):
		self.assertIn(self.booking.name, self.desk_event_names())
		self.assertNotIn(self.booking.name, self.portal_event_names())

	@BookingsTestSuite.change_settings("Booking Settings", {"not_confirmed_bookings_block_slot": 1})
	def test_portal_shows_unconfirmed_booking_that_blocks_its_slot(self):
		self.assertIn(self.booking.name, self.desk_event_names())
		self.assertIn(self.booking.name, self.portal_event_names())

	@BookingsTestSuite.change_settings("Booking Settings", {"not_confirmed_bookings_block_slot": 0})
	def test_cancelled_booking_stays_hidden_from_desk(self):
		self.booking.db_set("status", "Cancelled")
		self.assertNotIn(self.booking.name, self.desk_event_names())

	@BookingsTestSuite.change_settings("Booking Settings", {"not_confirmed_bookings_block_slot": 1})
	def test_portal_customer_cannot_read_desk_calendar(self):
		if not frappe.db.exists("User", PORTAL_USER):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": PORTAL_USER,
					"first_name": "John",
					"user_type": "Website User",
					"send_welcome_email": 0,
					"roles": [{"role": "Customer"}],
				}
			).insert(ignore_permissions=True)

		frappe.set_user(PORTAL_USER)
		with self.assertRaises(frappe.PermissionError):
			self.desk_event_names()
		self.assertIn(self.booking.name, self.portal_event_names())
