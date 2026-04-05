# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe

from bookings.tests.utils import BookingsTestSuite


class TestWebsiteNavbar(BookingsTestSuite):
	def test_website_navbar_includes_bookings_ui_link(self):
		website_settings = frappe.get_doc("Website Settings")
		self.assertEqual(website_settings.top_bar_items[-1].url, "/bookings-ui")
