# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, now_datetime, nowdate

from bookings.bookings.doctype.booking_credit.booking_credit import (
	get_balance,
	process_expired_booking_credits,
)
from bookings.bookings.doctype.booking_credit.test_booking_credit import (
	CUSTOMER,
	_make_credit_type,
	_make_test_fixtures,
)
from bookings.tests.utils import BookingsTestSuite


class IntegrationTestBookingCreditUsage(BookingsTestSuite):
	def setUp(self):
		super().setUp()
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

	def _fresh_negative_type(self, limit=0):
		name = f"_Test Credit Negative {frappe.generate_hash(length=6)}"
		_make_credit_type(name, allow_negative_balance=1, negative_balance_limit=limit)
		return name

	def test_over_consumption_takes_balance_below_zero(self):
		ct = self._fresh_negative_type()
		credit = self._create_and_submit_credit(ct, qty=5)

		usage = self._create_usage(ct, qty=8)
		usage.submit()

		credit.reload()
		self.assertEqual(credit.balance, -3)
		balance = get_balance(customer=CUSTOMER, booking_credit_type=ct)
		self.assertEqual(balance[ct], -3)

	def test_over_consumption_blocked_without_existing_credit(self):
		ct = self._fresh_negative_type()

		usage = self._create_usage(ct, qty=5)
		with self.assertRaises(frappe.ValidationError):
			usage.submit()

	def test_negative_balance_nets_against_future_credit(self):
		ct = self._fresh_negative_type()
		self._create_and_submit_credit(ct, qty=5)
		self._create_usage(ct, qty=8).submit()  # balance now -3

		self._create_and_submit_credit(ct, qty=10)

		balance = get_balance(customer=CUSTOMER, booking_credit_type=ct)
		self.assertEqual(balance[ct], 7)

	def test_over_consumption_cancel_restores_balance(self):
		ct = self._fresh_negative_type()
		credit = self._create_and_submit_credit(ct, qty=5)

		usage = self._create_usage(ct, qty=8)
		usage.submit()
		credit.reload()
		self.assertEqual(credit.balance, -3)

		usage.cancel()
		credit.reload()
		self.assertEqual(credit.balance, 5)

	def test_credit_limit_allows_up_to_the_limit(self):
		ct = self._fresh_negative_type(limit=3)
		self._create_and_submit_credit(ct, qty=2)

		# 2 available, deducting 5 lands the balance at exactly -3 (the limit)
		self._create_usage(ct, qty=5).submit()

		balance = get_balance(customer=CUSTOMER, booking_credit_type=ct)
		self.assertEqual(balance[ct], -3)

	def test_over_consumed_debt_survives_expiry(self):
		name = f"_Test Credit Negative Exp {frappe.generate_hash(length=6)}"
		_make_credit_type(name, validity="86400", allow_negative_balance=1)
		credit = self._create_and_submit_credit(name, qty=5)
		self._create_usage(name, qty=8).submit()  # balance now -3

		# Simulate the holder's validity elapsing: the debt must not be forgiven.
		frappe.db.set_value("Booking Credit", credit.name, "expiration_date", add_days(nowdate(), -1))
		process_expired_booking_credits()

		credit.reload()
		self.assertEqual(credit.is_expired, 0)
		self.assertEqual(credit.status, "Active")
		balance = get_balance(customer=CUSTOMER, booking_credit_type=name)
		self.assertEqual(balance[name], -3)

	def test_negative_balance_credit_stays_active_on_status_recompute(self):
		ct = self._fresh_negative_type()
		credit = self._create_and_submit_credit(ct, qty=5)
		self._create_usage(ct, qty=8).submit()  # balance now -3

		# Recomputing status must not drop the over-consumed credit out of the Active set,
		# otherwise the debt would silently vanish from every balance query.
		credit.reload()
		credit.set_status(update=True)

		credit.reload()
		self.assertEqual(credit.status, "Active")
		self.assertEqual(credit.balance, -3)

	def test_credit_limit_blocks_beyond_the_limit(self):
		ct = self._fresh_negative_type(limit=3)
		credit = self._create_and_submit_credit(ct, qty=2)

		# 2 available, deducting 6 would land at -4, past the -3 limit
		usage = self._create_usage(ct, qty=6)
		with self.assertRaises(frappe.ValidationError):
			usage.submit()

		# The rejected deduction must leave the existing balance untouched.
		credit.reload()
		self.assertEqual(credit.balance, 2)
