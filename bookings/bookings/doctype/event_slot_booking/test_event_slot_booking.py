# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime

from bookings.bookings.doctype.event_slot_booking import event_slot_booking
from bookings.bookings.doctype.event_slot_booking.event_slot_booking import (
	get_my_slot_bookings,
	register_for_slot,
)
from bookings.tests.utils import BookingsTestSuite


class IntegrationTestEventSlotBooking(BookingsTestSuite):
	"""
	Integration tests for EventSlotBooking.
	Use this class for testing interactions between multiple components.
	"""

	def test_my_slot_bookings_lists_upcoming_and_past_slots_of_current_user(self):
		user = make_user()
		other_user = make_user()
		event = make_event()
		older_past_slot = make_slot(event, days=-3)
		past_slot = make_slot(event, days=-2)
		first_slot = make_slot(event, days=2)
		second_slot = make_slot(event, days=1)
		other_slot = make_slot(event, days=3)
		other_past_slot = make_slot(event, days=-1)

		for slot in (older_past_slot, past_slot, first_slot, second_slot):
			register_for_slot(slot.name, user=user)
		for slot in (other_slot, other_past_slot):
			register_for_slot(slot.name, user=other_user)

		with self.set_user(user):
			bookings = get_my_slot_bookings()

		self.assertEqual(
			[row.event_slot for row in bookings["upcoming"]], [second_slot.name, first_slot.name]
		)
		self.assertEqual(bookings["upcoming"][0].slot_title, second_slot.slot_title)
		# Past registrations are listed too, most recent first.
		self.assertEqual([row.event_slot for row in bookings["past"]], [past_slot.name, older_past_slot.name])

	def test_my_slot_bookings_limits_past_slots(self):
		user = make_user()
		event = make_event()
		slots = [make_slot(event, days=-1 - index) for index in range(3)]
		for slot in slots:
			register_for_slot(slot.name, user=user)

		with (
			patch.object(event_slot_booking, "PAST_SLOT_BOOKINGS_LIMIT", 2),
			self.set_user(user),
		):
			bookings = get_my_slot_bookings()

		self.assertEqual([row.event_slot for row in bookings["past"]], [slots[0].name, slots[1].name])

	def test_my_slot_bookings_is_empty_for_guest(self):
		with self.set_user("Guest"):
			self.assertEqual(get_my_slot_bookings(), {"upcoming": [], "past": []})


def make_user():
	return (
		frappe.get_doc(
			{
				"doctype": "User",
				"email": f"volunteer.{frappe.generate_hash(length=8)}@example.com",
				"first_name": "Volunteer",
				"send_welcome_email": 0,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def make_event():
	return frappe.get_doc(
		{
			"doctype": "Event",
			"subject": f"Volunteer event {frappe.generate_hash(length=8)}",
			"event_type": "Public",
			"starts_on": add_days(now_datetime(), -5),
			"ends_on": add_days(now_datetime(), 5),
		}
	).insert(ignore_permissions=True)


def make_slot(event, days):
	starts_on = add_days(now_datetime(), days)
	return frappe.get_doc(
		{
			"doctype": "Event Slot",
			"event": event.name,
			"slot_title": f"Slot {frappe.generate_hash(length=8)}",
			"starts_on": starts_on,
			"ends_on": frappe.utils.add_to_date(starts_on, hours=2),
			"available_bookings": 2,
		}
	).insert(ignore_permissions=True)
