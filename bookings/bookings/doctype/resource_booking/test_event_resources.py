# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_to_date, get_datetime

from bookings.bookings.doctype.resource_booking.event_resources import get_event_resources
from bookings.bookings.doctype.resource_booking.test_resource_booking import BaseTestWithBookableItem


class TestEventResources(BaseTestWithBookableItem):
	def setUp(self):
		super().setUp()
		self.RESOURCE_1.db_set("image", "/files/coworking-space.jpg")
		self.party = self.make_event("Staff party", "2026-10-08 19:00:00")
		self.expo = self.make_event("Science expo", "2026-10-08 09:00:00")

	def make_event(self, subject, starts_on):
		event = frappe.get_doc(
			doctype="Event", subject=subject, starts_on=starts_on, event_type="Private"
		).insert(ignore_permissions=True)
		self.addCleanup(event.delete, ignore_permissions=True)
		return event

	def book_for(self, event, starts_on, hours=1):
		starts_on = get_datetime(starts_on)
		booking = self.makeBookingWithAutocleanup(
			self.RESOURCE_1.name, starts_on, add_to_date(starts_on, hours=hours)
		)
		booking.db_set("event", event.name)
		return booking

	def test_bookings_are_grouped_by_event_in_start_order(self):
		late = self.book_for(self.party, "2026-10-08 21:00:00")
		early = self.book_for(self.party, "2026-10-08 19:00:00")
		expo = self.book_for(self.expo, "2026-10-08 09:00:00")

		resources = get_event_resources([self.party.name, self.expo.name])

		self.assertEqual([b.name for b in resources[self.party.name]], [early.name, late.name])
		self.assertEqual([b.name for b in resources[self.expo.name]], [expo.name])
		booking = resources[self.expo.name][0]
		self.assertEqual(booking.booking_resource, self.RESOURCE_1.name)
		self.assertEqual(booking.image, "/files/coworking-space.jpg")
		self.assertEqual(booking.status, "Confirmed")

	def test_cancelled_bookings_are_left_out(self):
		kept = self.book_for(self.party, "2026-10-08 19:00:00")
		self.book_for(self.party, "2026-10-08 21:00:00").db_set("status", "Cancelled")

		resources = get_event_resources([self.party.name])

		self.assertEqual([b.name for b in resources[self.party.name]], [kept.name])

	def test_events_without_bookings_are_absent(self):
		self.book_for(self.party, "2026-10-08 19:00:00")

		resources = get_event_resources(frappe.as_json([self.party.name, self.expo.name]))

		self.assertIn(self.party.name, resources)
		self.assertNotIn(self.expo.name, resources)
		self.assertEqual(get_event_resources([]), {})
