# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_to_date, getdate

from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.booking import get_events_for_portal_calendar, get_resources


class TestPlanningLoginRequired(BookingsTestSuite):
	"""The portal planning calendar can be restricted to logged-in users via the
	`planning_login_required` option in Booking Settings (see home.vue / booking.py)."""

	def setUp(self):
		super().setUp()

		item_group = frappe.get_value("Item Group", {"parent_item_group": ""})

		self.resource = frappe.get_doc({
			"doctype": "Booking Resource",
			"label": "_Test Planning Login Resource",
			"item_group": item_group,
			"simultaneous_bookings_allowed": 1,
			"disabled": 0,
		}).insert(ignore_if_duplicate=True)

		self.booking_start = add_to_date(getdate(), days=1, hours=10)
		self.booking = frappe.get_doc({
			"doctype": "Resource Booking",
			"booking_resource": self.resource.name,
			"starts_on": self.booking_start,
			"ends_on": add_to_date(self.booking_start, hours=1),
			"status": "Confirmed",
			"user": frappe.session.user,
		}).insert(ignore_permissions=True)

		self._original_flag = frappe.db.get_single_value("Booking Settings", "planning_login_required")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Booking Settings", "planning_login_required", self._original_flag)
		self.booking.delete(ignore_permissions=True)
		self.resource.delete()
		super().tearDown()

	def _calendar_window(self):
		start = add_to_date(self.booking_start, days=-1).isoformat()
		end = add_to_date(self.booking_start, days=2).isoformat()
		return start, end

	def _set_flag(self, value: bool):
		frappe.db.set_single_value("Booking Settings", "planning_login_required", int(value))

	def test_guest_sees_planning_when_option_disabled(self):
		self._set_flag(False)
		frappe.set_user("Guest")

		resource_ids = [r["id"] for r in get_resources("Resource Booking", "booking_resource")]
		self.assertIn(self.resource.name, resource_ids)

		start, end = self._calendar_window()
		event_ids = [e["id"] for e in get_events_for_portal_calendar(start, end)]
		self.assertIn(self.booking.name, event_ids)

	def test_guest_is_blocked_when_option_enabled(self):
		self._set_flag(True)
		frappe.set_user("Guest")

		self.assertEqual(get_resources("Resource Booking", "booking_resource"), [])

		start, end = self._calendar_window()
		self.assertEqual(get_events_for_portal_calendar(start, end), [])

	def test_logged_in_user_sees_planning_when_option_enabled(self):
		self._set_flag(True)
		# Stays as the test-suite user (Administrator), i.e. not a Guest.

		resource_ids = [r["id"] for r in get_resources("Resource Booking", "booking_resource")]
		self.assertIn(self.resource.name, resource_ids)

		start, end = self._calendar_window()
		event_ids = [e["id"] for e in get_events_for_portal_calendar(start, end)]
		self.assertIn(self.booking.name, event_ids)
