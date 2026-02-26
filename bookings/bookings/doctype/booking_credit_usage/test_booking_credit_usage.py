# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import now_datetime, nowdate

from bookings.bookings.doctype.booking_credit.booking_credit import get_balance
from bookings.bookings.doctype.booking_credit.test_booking_credit import (
	CUSTOMER,
	_make_credit_type,
	_make_test_fixtures,
)


class IntegrationTestBookingCreditUsage(IntegrationTestCase):

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_make_test_fixtures()

	def _fresh_credit_type(self):
		name = f"_Test Credit Usage {frappe.generate_hash(length=6)}"
		_make_credit_type(name)
		return name

	def _create_and_submit_credit(self, credit_type, qty=10):
		credit = frappe.get_doc(
			{
				"doctype": "Booking Credit",
				"date": nowdate(),
				"customer": CUSTOMER,
				"quantity": qty,
				"booking_credit_type": credit_type,
			}
		)
		credit.insert(ignore_permissions=True)
		credit.submit()
		return credit

	def _create_usage(self, credit_type, qty=3):
		usage = frappe.get_doc(
			{
				"doctype": "Booking Credit Usage",
				"datetime": now_datetime(),
				"customer": CUSTOMER,
				"quantity": qty,
				"booking_credit_type": credit_type,
			}
		)
		usage.insert(ignore_permissions=True)
		return usage

	def test_usage_creates_negative_ledger_entry(self):
		ct = self._fresh_credit_type()
		self._create_and_submit_credit(ct, qty=10)

		usage = self._create_usage(ct, qty=3)
		usage.submit()

		ledger = frappe.get_all(
			"Booking Credit Ledger",
			filters={"booking_credit_usage": usage.name, "docstatus": 1},
			fields=["credits"],
		)
		self.assertEqual(len(ledger), 1)
		self.assertEqual(ledger[0].credits, -3)

	def test_usage_cancel_restores_balance(self):
		ct = self._fresh_credit_type()
		credit = self._create_and_submit_credit(ct, qty=10)

		usage = self._create_usage(ct, qty=3)
		usage.submit()

		credit.reload()
		self.assertEqual(credit.balance, 7)

		usage.cancel()

		credit.reload()
		self.assertEqual(credit.balance, 10)

	def test_insufficient_credits_blocks_usage(self):
		ct = self._fresh_credit_type()
		self._create_and_submit_credit(ct, qty=5)

		usage = self._create_usage(ct, qty=10)
		with self.assertRaises(frappe.ValidationError):
			usage.submit()

	def test_usage_balance_decreases_correctly(self):
		ct = self._fresh_credit_type()
		self._create_and_submit_credit(ct, qty=10)

		usage = self._create_usage(ct, qty=4)
		usage.submit()

		balance = get_balance(customer=CUSTOMER, booking_credit_type=ct)
		self.assertEqual(balance[ct], 6)
