# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from bookings.bookings.doctype.booking_credit.test_booking_credit import (
	CREDIT_TYPE,
	CUSTOMER,
	_make_credit_type,
	_make_test_fixtures,
)
from bookings.bookings.doctype.booking_credit_ledger.booking_credit_ledger import (
	create_ledger_entry,
)

LEDGER_CREDIT_TYPE = "_Test Credit Ledger"


class IntegrationTestBookingCreditLedger(IntegrationTestCase):

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_make_test_fixtures()
		_make_credit_type(LEDGER_CREDIT_TYPE)

	def _create_and_submit_credit(self, qty=10, date=None):
		credit = frappe.get_doc(
			{
				"doctype": "Booking Credit",
				"date": date or nowdate(),
				"customer": CUSTOMER,
				"quantity": qty,
				"booking_credit_type": LEDGER_CREDIT_TYPE,
			}
		)
		credit.insert(ignore_permissions=True)
		credit.submit()
		return credit

	def test_ledger_entry_created_on_credit_submit(self):
		credit = self._create_and_submit_credit(qty=10)

		ledger = frappe.get_all(
			"Booking Credit Ledger",
			filters={"booking_credit": credit.name, "docstatus": 1},
			fields=["credits"],
		)
		self.assertEqual(len(ledger), 1)
		self.assertEqual(ledger[0].credits, 10)

	def test_fifo_consumption_oldest_first(self):
		older = self._create_and_submit_credit(qty=5, date=add_days(nowdate(), -2))
		newer = self._create_and_submit_credit(qty=5)

		create_ledger_entry(
			customer=CUSTOMER,
			date=nowdate(),
			credits=-3,
			booking_credit_type=LEDGER_CREDIT_TYPE,
		)

		older.reload()
		newer.reload()
		self.assertEqual(older.balance, 2)
		self.assertEqual(newer.balance, 5)

	def test_deduction_without_credits_raises_error(self):
		# Use main CREDIT_TYPE which has no credits for this customer in this test
		with self.assertRaises(frappe.ValidationError):
			create_ledger_entry(
				customer=CUSTOMER,
				date=nowdate(),
				credits=-1,
				booking_credit_type=CREDIT_TYPE,
			)
