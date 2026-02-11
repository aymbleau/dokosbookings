# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, getdate

from bookings.ui.api_handlers.booking import get_resources


class TestGetResources(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		item_group = frappe.get_value("Item Group", {"parent_item_group": ""})

		cls.calendar = frappe.get_doc({
			"doctype": "Resource Booking Calendar",
			"calendar_title": "_Test Calendar for get_resources",
			"booking_calendar": [
				{"day": d, "start_time": "08:00:00", "end_time": "18:00:00"}
				for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
			],
		}).insert(ignore_if_duplicate=True)

		cls.resource_with_booking = frappe.get_doc({
			"doctype": "Booking Resource",
			"label": "_Test Resource With Booking",
			"item_group": item_group,
			"simultaneous_bookings_allowed": 1,
			"disabled": 0,
		}).insert(ignore_if_duplicate=True)

		cls.resource_without_booking = frappe.get_doc({
			"doctype": "Booking Resource",
			"label": "_Test Resource Without Booking",
			"item_group": item_group,
			"simultaneous_bookings_allowed": 1,
			"disabled": 0,
		}).insert(ignore_if_duplicate=True)

		cls.resource_disabled = frappe.get_doc({
			"doctype": "Booking Resource",
			"label": "_Test Resource Disabled",
			"item_group": item_group,
			"simultaneous_bookings_allowed": 1,
			"disabled": 1,
		}).insert(ignore_if_duplicate=True)

		tomorrow = add_to_date(getdate(), days=1, hours=10)
		cls.booking = frappe.get_doc({
			"doctype": "Resource Booking",
			"booking_resource": cls.resource_with_booking.name,
			"starts_on": tomorrow,
			"ends_on": add_to_date(tomorrow, hours=1),
			"status": "Confirmed",
			"user": frappe.session.user,
		}).insert(ignore_permissions=True)

	@classmethod
	def tearDownClass(cls):
		cls.booking.delete(ignore_permissions=True)
		cls.resource_disabled.delete()
		cls.resource_without_booking.delete()
		cls.resource_with_booking.delete()
		cls.calendar.delete()
		super().tearDownClass()

	def test_get_resources_returns_all_active_resources(self):
		"""Active resources without bookings must appear in planning view."""
		resources = get_resources("Resource Booking", "booking_resource")
		resource_ids = [r["id"] for r in resources]

		self.assertIn(self.resource_with_booking.name, resource_ids)
		self.assertIn(self.resource_without_booking.name, resource_ids)
		self.assertNotIn(self.resource_disabled.name, resource_ids)
