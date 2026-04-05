# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import UnitTestCase

from bookings.tests.utils import BookingsTestSuite

from bookings.ui.utils import convert_system_time_to_utc, normalize_utc_to_system


class TestBookingsUtils(UnitTestCase):
	@BookingsTestSuite.change_settings("System Settings", {"time_zone": "Europe/Paris"})
	def test_datetime_conversion_handling(self):
		self.assertEqual(normalize_utc_to_system("2025-01-01T12:00:00").isoformat(), "2025-01-01T12:00:00")
		self.assertEqual(normalize_utc_to_system("2025-01-01T12:00:00Z").isoformat(), "2025-01-01T13:00:00")
		self.assertEqual(
			normalize_utc_to_system("2025-01-01T12:00:00+07:00").isoformat(), "2025-01-01T06:00:00"
		)
		self.assertEqual(
			normalize_utc_to_system("2025-01-01T12:00:00-07:00").isoformat(), "2025-01-01T20:00:00"
		)
		self.assertEqual(
			convert_system_time_to_utc(normalize_utc_to_system("2025-01-01T12:00:00+07:00")).isoformat(),
			"2025-01-01T05:00:00+00:00",
		)
