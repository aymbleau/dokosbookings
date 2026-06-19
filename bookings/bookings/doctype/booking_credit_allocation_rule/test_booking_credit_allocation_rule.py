# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import nowdate

from bookings.tests.utils import BookingsTestSuite

CUSTOMER = "_Test BC Customer"
ITEM = "_Test BC Item"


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


def _make_credit_type(name):
	if frappe.db.exists("Booking Credit Type", name):
		return
	frappe.get_doc(
		{
			"doctype": "Booking Credit Type",
			"label": name,
			"item": ITEM,
			"uom": "Unit",
			"credits": 1,
		}
	).insert(ignore_permissions=True)


class IntegrationTestBookingCreditAllocationRule(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		_make_test_fixtures()

	def _fresh_credit_type(self):
		name = f"_Test Credit Alloc {frappe.generate_hash(length=6)}"
		_make_credit_type(name)
		return name

	def test_once_rule_generates_credits_on_submit(self):
		ct = self._fresh_credit_type()
		rule = frappe.get_doc(
			{
				"doctype": "Booking Credit Allocation Rule",
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"recurrence": "Once",
				"quantity": 5,
				"start_date": nowdate(),
			}
		)
		rule.insert(ignore_permissions=True)
		rule.submit()

		credits = frappe.get_all(
			"Booking Credit",
			filters={
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"docstatus": 1,
			},
			fields=["quantity"],
		)
		self.assertEqual(len(credits), 1)
		self.assertEqual(credits[0].quantity, 5)

	def test_once_rule_does_not_duplicate_on_reprocess(self):
		ct = self._fresh_credit_type()
		rule = frappe.get_doc(
			{
				"doctype": "Booking Credit Allocation Rule",
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"recurrence": "Once",
				"quantity": 3,
				"start_date": nowdate(),
			}
		)
		rule.insert(ignore_permissions=True)
		rule.submit()

		rule.process()

		credits = frappe.get_all(
			"Booking Credit",
			filters={
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"docstatus": 1,
			},
		)
		self.assertEqual(len(credits), 1)

	def test_recurring_rule_generates_credits_on_submit(self):
		"""A recurring rule whose start_date is today should create a credit on submit."""
		ct = self._fresh_credit_type()
		rule = frappe.get_doc(
			{
				"doctype": "Booking Credit Allocation Rule",
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"recurrence": "Every 3 Months",
				"quantity": 24,
				"start_date": nowdate(),
			}
		)
		rule.insert(ignore_permissions=True)
		rule.submit()

		credits = frappe.get_all(
			"Booking Credit",
			filters={
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"docstatus": 1,
			},
			fields=["quantity"],
		)
		self.assertEqual(len(credits), 1)
		self.assertEqual(credits[0].quantity, 24)

	def test_recurring_rule_does_not_duplicate_on_reprocess(self):
		"""Reprocessing a recurring rule on the same day should not create a second credit."""
		ct = self._fresh_credit_type()
		rule = frappe.get_doc(
			{
				"doctype": "Booking Credit Allocation Rule",
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"recurrence": "Every Month",
				"quantity": 10,
				"start_date": nowdate(),
			}
		)
		rule.insert(ignore_permissions=True)
		rule.submit()

		# Reprocess — should not create a duplicate
		rule.process()

		credits = frappe.get_all(
			"Booking Credit",
			filters={
				"customer": CUSTOMER,
				"booking_credit_type": ct,
				"docstatus": 1,
			},
		)
		self.assertEqual(len(credits), 1)
