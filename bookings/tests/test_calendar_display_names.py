# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_to_date, getdate

from bookings.bookings.doctype.resource_booking.resource_booking import get_events_for_calendar
from bookings.tests.utils import BookingsTestSuite


class TestCalendarDisplayNames(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		item_group = frappe.get_value("Item Group", {"parent_item_group": ""})
		self.resource = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": "_Test Display Names Resource",
				"item_group": item_group,
				"simultaneous_bookings_allowed": 1,
				"disabled": 0,
			}
		).insert(ignore_if_duplicate=True)
		self.customer = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": "_Test Display Names Customer",
				"customer_group": "_Test Customer Group",
				"territory": "_Test Territory",
			}
		).insert(ignore_if_duplicate=True)
		self.start = add_to_date(getdate(), days=1, hours=10)

	def make_booking(self, **kwargs):
		return frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": self.resource.name,
				"starts_on": self.start,
				"ends_on": add_to_date(self.start, hours=1),
				"status": "Confirmed",
				**kwargs,
			}
		).insert(ignore_permissions=True)

	def get_event(self, booking):
		events = get_events_for_calendar(
			"Resource Booking",
			add_to_date(self.start, days=-1),
			add_to_date(self.start, days=1),
			field_map={"start": "starts_on", "title": "title"},
		)
		return next(event for event in events if event["name"] == booking.name)

	def test_event_carries_the_party_title(self):
		booking = self.make_booking(party_type="Customer", party_name=self.customer.name)
		event = self.get_event(booking)
		self.assertEqual(event["party_title"], self.customer.customer_name)

	def test_event_carries_the_user_full_name(self):
		booking = self.make_booking(user="Administrator")
		event = self.get_event(booking)
		full_name = frappe.db.get_value("User", "Administrator", "full_name") or "Administrator"
		self.assertEqual(event["user_full_name"], full_name)
		self.assertIsNone(event["party_title"])
