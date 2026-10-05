# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe

from bookings.bookings.doctype.resource_booking.resource_booking import get_default_sales_taxes
from bookings.tests.utils import BookingsTestSuite

TEMPLATE_DOCTYPE = "Sales Taxes and Charges Template"
COMPANY = "_Test Company"
USER = "bookings-taxes-roleless@example.com"


class TestDefaultSalesTaxes(BookingsTestSuite):
	def setUp(self) -> None:
		super().setUp()
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def make_default_template(self) -> str:
		frappe.db.set_value(TEMPLATE_DOCTYPE, {"company": COMPANY}, "is_default", 0)
		template = frappe.get_doc(
			{
				"doctype": TEMPLATE_DOCTYPE,
				"title": "_Test Bookings Default Taxes",
				"company": COMPANY,
				"is_default": 1,
				"taxes": [
					{
						"charge_type": "On Net Total",
						"account_head": "_Test Account VAT - _TC",
						"description": "VAT",
						"rate": 10,
					}
				],
			}
		).insert()
		return template.name

	def make_roleless_user(self) -> str:
		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{"doctype": "User", "email": USER, "first_name": "Roleless", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		return USER

	def test_returns_the_default_template_with_its_rows(self):
		template = self.make_default_template()

		taxes = get_default_sales_taxes(COMPANY)

		self.assertEqual(taxes["taxes_and_charges"], template)
		self.assertEqual(len(taxes["taxes"]), 1)

	def test_skips_the_template_permission_check(self):
		try:
			from erpnext.accounts.services.taxes import _get_default_taxes_and_charges
		except ImportError:
			self.skipTest("This ERPNext has no permission check on the default taxes template")

		template = self.make_default_template()
		frappe.set_user(self.make_roleless_user())
		self.assertFalse(frappe.has_permission(TEMPLATE_DOCTYPE, "select"))

		taxes = get_default_sales_taxes(COMPANY)

		self.assertEqual(taxes["taxes_and_charges"], template)
