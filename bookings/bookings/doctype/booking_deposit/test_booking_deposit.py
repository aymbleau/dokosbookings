# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from bookings.tests.utils import BookingsTestSuite
from frappe.utils import nowdate

test_dependencies = ["Customer"]


class TestBookingDeposit(BookingsTestSuite):
	def _create_deposit(self, amount=1000, customer="_Test Customer"):
		company = frappe.db.get_single_value("Global Defaults", "default_company") or "_Test Company"
		deposit = frappe.get_doc(
			{
				"doctype": "Booking Deposit",
				"customer": customer,
				"company": company,
				"amount": amount,
				"posting_date": nowdate(),
			}
		)
		deposit.insert(ignore_permissions=True)
		return deposit

	def test_deposit_requested_on_submit(self):
		deposit = self._create_deposit()
		deposit.submit()

		deposit.reload()
		self.assertEqual(deposit.status, "Requested")

	def test_deposit_cancelled_on_cancel(self):
		deposit = self._create_deposit()
		deposit.submit()
		deposit.cancel()

		deposit.reload()
		self.assertEqual(deposit.status, "Cancelled")

	def test_deposit_refund_requires_deposit_account(self):
		"""Triggering a refund without a booking deposit account raises an error."""
		deposit = self._create_deposit()
		deposit.submit()

		company = frappe.db.get_single_value("Global Defaults", "default_company") or "_Test Company"
		frappe.db.set_value("Company", company, "booking_deposit_account", None)

		with self.assertRaises(frappe.ValidationError):
			deposit.trigger_refund("Cash")
