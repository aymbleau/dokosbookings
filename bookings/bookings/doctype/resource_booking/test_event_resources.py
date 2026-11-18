# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime

from bookings.bookings.doctype.resource_booking.event_resources import (
	_book_for_target_event,
	copy_bookings_from_event,
	get_event_resources,
)
from bookings.bookings.doctype.resource_booking.test_resource_booking import BaseTestWithBookableItem


class EventBookingTestCase(BaseTestWithBookableItem):
	def setUp(self):
		super().setUp()
		self.party = self.make_event("Staff party", "2026-10-08 19:00:00")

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


class TestEventResources(EventBookingTestCase):
	def setUp(self):
		super().setUp()
		self.RESOURCE_1.db_set("image", "/files/coworking-space.jpg")
		self.expo = self.make_event("Science expo", "2026-10-08 09:00:00")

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


class TestCopyBookingsFromEvent(EventBookingTestCase):
	def setUp(self):
		super().setUp()
		self.next_party = self.make_event("Staff party next year", "2026-10-09 19:00:00")

	def make_copy(self):
		result = copy_bookings_from_event(self.party.name, self.next_party.name)
		for row in result["copied"]:
			self.addCleanup(
				frappe.delete_doc, "Resource Booking", row["name"], force=True, ignore_permissions=True
			)
		return result

	def test_bookings_keep_their_offset_and_duration(self):
		# Booked one hour before the event starts, for two hours
		self.book_for(self.party, "2026-10-08 18:00:00", hours=2)

		result = self.make_copy()

		self.assertEqual(len(result["copied"]), 1)
		self.assertEqual(result["skipped"], [])
		copy = frappe.get_doc("Resource Booking", result["copied"][0]["name"])
		self.assertEqual(copy.event, self.next_party.name)
		self.assertEqual(copy.booking_resource, self.RESOURCE_1.name)
		self.assertEqual(copy.starts_on, get_datetime("2026-10-09 18:00:00"))
		self.assertEqual(copy.ends_on, get_datetime("2026-10-09 20:00:00"))
		self.assertEqual(copy.status, "Not confirmed")

	def test_cancelled_bookings_are_not_copied(self):
		self.book_for(self.party, "2026-10-08 19:00:00").db_set("status", "Cancelled")

		self.assertEqual(self.make_copy(), {"copied": [], "skipped": []})

	def test_source_bookings_are_left_untouched(self):
		source = self.book_for(self.party, "2026-10-08 19:00:00")

		self.make_copy()

		source.reload()
		self.assertEqual(source.event, self.party.name)
		self.assertEqual(source.status, "Confirmed")

	def test_a_resource_that_cannot_be_booked_is_skipped_with_its_reason(self):
		self.book_for(self.party, "2026-10-08 19:00:00")
		self.book_for(self.party, "2026-10-08 20:00:00")
		real = _book_for_target_event

		def fail_on_first(booking, source, target):
			if get_datetime(booking.starts_on) == get_datetime("2026-10-08 19:00:00"):
				frappe.throw(_("The resource is not available"))
			return real(booking, source, target)

		with patch(
			"bookings.bookings.doctype.resource_booking.event_resources._book_for_target_event",
			side_effect=fail_on_first,
		):
			result = self.make_copy()

		self.assertEqual(len(result["copied"]), 1)
		self.assertEqual(len(result["skipped"]), 1)
		self.assertIn("not available", result["skipped"][0]["reason"])

	def test_copying_from_the_same_event_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			copy_bookings_from_event(self.party.name, self.party.name)

	def test_a_user_who_cannot_create_bookings_is_refused(self):
		source = self.book_for(self.party, "2026-10-08 19:00:00")
		email = "event-copy-no-booking@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				doctype="User",
				email=email,
				first_name="No booking",
				send_welcome_email=0,
				roles=[{"role": "Accounts User"}],
			).insert(ignore_permissions=True)
		self.assertFalse(frappe.has_permission("Resource Booking", "create", user=email))
		# Shared for read only: the user sees the source booking but may not create one.
		frappe.share.add("Resource Booking", source.name, email, read=1, notify=0)
		self.party.db_set("event_type", "Public")
		self.next_party.db_set("event_type", "Public")

		frappe.set_user(email)
		self.addCleanup(frappe.set_user, "Administrator")
		with self.assertRaises(frappe.PermissionError):
			copy_bookings_from_event(self.party.name, self.next_party.name)

		self.assertFalse(frappe.db.exists("Resource Booking", {"event": self.next_party.name}))
