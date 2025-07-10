# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase


class TestWebsiteNavbar(IntegrationTestCase):
	def test_website_navbar_includes_bookings_ui_link(self):
		website_settings = frappe.get_doc("Website Settings")
		self.assertEqual(website_settings.top_bar_items[-1].url, "/bookings-ui")
