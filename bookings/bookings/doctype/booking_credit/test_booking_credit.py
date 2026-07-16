# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, nowdate

from bookings.bookings.doctype.booking_credit.booking_credit import (
	get_balance,
	process_expired_booking_credits,
)
from bookings.tests.utils import BookingsTestSuite

CREDIT_TYPE = "_Test Credit Short"
CUSTOMER = "_Test BC Customer"
ITEM = "_Test BC Item"


def _make_credit_type(name, validity=None, allow_negative_balance=0, negative_balance_limit=0):
	if frappe.db.exists("Booking Credit Type", name):
		return
	doc = {
		"doctype": "Booking Credit Type",
		"label": name,
		"item": ITEM,
		"uom": "Unit",
		"credits": 1,
		"allow_negative_balance": allow_negative_balance,
		"negative_balance_limit": negative_balance_limit,
	}
	if validity:
		doc["validity"] = validity
	frappe.get_doc(doc).insert(ignore_permissions=True)


def _make_test_fixtures():
	if not frappe.db.exists("Item", ITEM):
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": ITEM,
				"item_name": ITEM,
				"item_group": frappe.get_all("Item Group", limit=1, pluck="name")[0],
				"is_stock_item": 0,
				"stock_uom": "Unit",
			}
		).insert(ignore_permissions=True)

	if not frappe.db.exists("Customer", CUSTOMER):
		frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": CUSTOMER,
				"customer_group": frappe.get_all("Customer Group", limit=1, pluck="name")[0],
				"territory": frappe.get_all("Territory", limit=1, pluck="name")[0],
			}
		).insert(ignore_permissions=True)

	_make_credit_type(CREDIT_TYPE, validity="86400")


class IntegrationTestBookingCredit(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		_make_test_fixtures()

	def _fresh_credit_type(self):
		name = f"_Test Credit {frappe.generate_hash(length=6)}"
		_make_credit_type(name, validity="86400")
		return name

	def _create_credit(self, qty=10, date=None, credit_type=None):
		ct = credit_type or CREDIT_TYPE
		credit = frappe.get_doc(
			{
				"doctype": "Booking Credit",
				"date": date or nowdate(),
				"customer": CUSTOMER,
				"quantity": qty,
				"booking_credit_type": ct,
			}
		)
		credit.insert(ignore_permissions=True)
		return credit

	def test_credit_creation_sets_expiration_date(self):
		credit = self._create_credit(qty=5)
		self.assertEqual(credit.expiration_date, add_days(nowdate(), 1))

	def test_credit_balance_matches_quantity(self):
		ct = self._fresh_credit_type()
		credit = self._create_credit(qty=10, credit_type=ct)
		credit.submit()

		balance = get_balance(customer=CUSTOMER, booking_credit_type=ct)
		self.assertEqual(balance[ct], 10)

	def test_credit_not_expired_before_expiration(self):
		credit = self._create_credit(qty=5)
		credit.submit()

		process_expired_booking_credits()

		credit.reload()
		self.assertEqual(credit.is_expired, 0)
		self.assertEqual(credit.status, "Active")

	def test_credit_expired_by_scheduler_after_expiration(self):
		credit = self._create_credit(qty=5, date=add_days(nowdate(), -2))
		credit.submit()

		process_expired_booking_credits()

		credit.reload()
		self.assertEqual(credit.is_expired, 1)
		self.assertEqual(credit.status, "Expired")

	def test_expired_credit_excluded_from_balance(self):
		ct = self._fresh_credit_type()
		credit = self._create_credit(qty=5, date=add_days(nowdate(), -2), credit_type=ct)
		credit.submit()

		process_expired_booking_credits()

		balance = get_balance(customer=CUSTOMER, booking_credit_type=ct)
		self.assertEqual(balance.get(ct, 0), 0)
