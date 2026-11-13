# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
from erpnext.accounts.party import get_party_account
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from frappe.utils import nowdate
from frappe.www.printview import get_print_format

from bookings.bookings.doctype.booking_deposit.booking_deposit import BookingDeposit
from bookings.tests.utils import BookingsTestSuite

test_dependencies = ["Customer"]


def get_test_company():
	return frappe.db.get_single_value("Global Defaults", "default_company") or "_Test Company"


def setup_deposit_accounting(company):
	if not frappe.db.get_value("Company", company, "booking_deposit_account"):
		liability_group = frappe.db.get_value(
			"Account",
			{"company": company, "is_group": 1, "root_type": "Liability", "parent_account": ("is", "set")},
		)
		deposit_account = frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": "Booking Deposits Received",
				"company": company,
				"parent_account": liability_group,
			}
		).insert(ignore_if_duplicate=True)
		frappe.db.set_value("Company", company, "booking_deposit_account", deposit_account.name)

	cash = frappe.get_doc("Mode of Payment", "Cash")
	if not cash.get_company_default_account(company):
		cash.append(
			"accounts",
			{
				"company": company,
				"default_account": frappe.db.get_value(
					"Account", {"company": company, "account_type": "Cash", "is_group": 0}
				),
			},
		)
		cash.save()

	return frappe.db.get_value("Company", company, "booking_deposit_account")


def make_deposit_type(deposit_type, default_amount=0):
	return frappe.get_doc(
		{"doctype": "Booking Deposit Type", "deposit_type": deposit_type, "default_amount": default_amount}
	).insert(ignore_if_duplicate=True)


class TestBookingDeposit(BookingsTestSuite):
	def setUp(self):
		make_deposit_type("Key", 50)
		super().setUp()

	def _create_deposit(self, amount=1000, customer="_Test Customer", **kwargs):
		deposit = frappe.get_doc(
			{
				"doctype": "Booking Deposit",
				"customer": customer,
				"company": get_test_company(),
				"deposit_type": "Key",
				"amount": amount,
				"posting_date": nowdate(),
				**kwargs,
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
		deposit.db_set("status", "Paid")

		frappe.db.set_value("Company", get_test_company(), "booking_deposit_account", None)

		with self.assertRaises(frappe.ValidationError):
			deposit.trigger_refund("Cash")

	def test_payment_and_refund_post_mirrored_journal_entries(self):
		deposit_account = setup_deposit_accounting(get_test_company())
		deposit = self._create_deposit(amount=50)
		deposit.submit()

		deposit.record_payment("Cash")
		deposit.reload()
		self.assertEqual(deposit.status, "Paid")
		self.assertEqual(self._deposit_account_balance(deposit.payment_journal_entry, deposit_account), -50)

		deposit.trigger_refund("Cash")
		deposit.reload()
		self.assertEqual(deposit.status, "Refunded")
		self.assertEqual(self._deposit_account_balance(deposit.refund_entry, deposit_account), 50)

	def test_deposit_paid_twice_is_refused(self):
		setup_deposit_accounting(get_test_company())
		deposit = self._create_deposit(amount=50)
		deposit.submit()
		deposit.record_payment("Cash")
		deposit.reload()

		with self.assertRaises(frappe.ValidationError):
			deposit.record_payment("Cash")

	def test_deposit_charged_on_an_order_is_paid_with_its_invoice(self):
		sales_order = make_sales_order()
		deposit = self._create_deposit(amount=50, company=sales_order.company, sales_order=sales_order.name)
		deposit.submit()

		invoice = make_sales_invoice(sales_order.name)
		invoice.submit()
		self.assertEqual(frappe.db.get_value("Booking Deposit", deposit.name, "status"), "Requested")

		get_payment_entry("Sales Invoice", invoice.name).submit()

		self.assertEqual(frappe.db.get_value("Sales Invoice", invoice.name, "status"), "Paid")
		self.assertEqual(frappe.db.get_value("Booking Deposit", deposit.name, "status"), "Paid")

	def test_deposit_charged_on_an_order_is_paid_with_its_advance(self):
		sales_order = make_sales_order()
		deposit = self._create_deposit(amount=50, company=sales_order.company, sales_order=sales_order.name)
		deposit.submit()

		get_payment_entry("Sales Order", sales_order.name).submit()

		self.assertEqual(frappe.db.get_value("Booking Deposit", deposit.name, "status"), "Paid")

	def test_refunded_deposit_stays_refunded_when_its_order_is_paid_again(self):
		sales_order = make_sales_order()
		setup_deposit_accounting(sales_order.company)
		deposit = self._create_deposit(amount=50, company=sales_order.company, sales_order=sales_order.name)
		deposit.submit()
		payment = get_payment_entry("Sales Order", sales_order.name)
		payment.submit()
		frappe.get_doc("Booking Deposit", deposit.name).trigger_refund("Cash")

		# Marked paid again, a refunded deposit could be refunded a second time
		payment.cancel()
		get_payment_entry("Sales Order", sales_order.name).submit()

		self.assertEqual(frappe.db.get_value("Booking Deposit", deposit.name, "status"), "Refunded")

	def test_deposit_follows_its_order_through_cancel_and_amend(self):
		sales_order = make_sales_order()
		deposit = self._create_deposit(amount=50, company=sales_order.company, sales_order=sales_order.name)
		deposit.submit()

		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc("Booking Deposit", deposit.name).cancel()

		sales_order.cancel()
		self.assertEqual(frappe.db.get_value("Booking Deposit", deposit.name, "docstatus"), 1)

		amended_order = frappe.copy_doc(sales_order)
		amended_order.docstatus = 0
		amended_order.amended_from = sales_order.name
		amended_order.insert()
		amended_order.submit()

		self.assertEqual(
			frappe.db.get_value("Booking Deposit", deposit.name, "sales_order"), amended_order.name
		)

	def test_deposit_charged_on_an_order_cannot_be_paid_separately(self):
		setup_deposit_accounting(get_test_company())
		deposit = self._create_deposit(amount=50)
		deposit.submit()
		# Deposits charged at signature are paid with the order's first invoice
		deposit.db_set("sales_order", "SAL-ORD-TEST-DEPOSIT")

		with self.assertRaises(frappe.ValidationError):
			deposit.record_payment("Cash")

		self.assertFalse(frappe.db.get_value("Booking Deposit", deposit.name, "payment_journal_entry"))

	def test_refunded_deposit_cannot_be_cancelled(self):
		setup_deposit_accounting(get_test_company())
		deposit = self._create_deposit(amount=50)
		deposit.submit()
		deposit.record_payment("Cash")
		deposit.trigger_refund("Cash")

		with self.assertRaises(frappe.ValidationError):
			deposit.cancel()

		self.assertEqual(frappe.db.get_value("Journal Entry", deposit.refund_entry, "docstatus"), 1)

	def test_cancelling_a_paid_deposit_cancels_its_payment(self):
		setup_deposit_accounting(get_test_company())
		deposit = self._create_deposit(amount=50)
		deposit.submit()
		deposit.record_payment("Cash")
		deposit.reload()

		deposit.cancel()

		self.assertEqual(frappe.db.get_value("Journal Entry", deposit.payment_journal_entry, "docstatus"), 2)

	def _paid_deposit(self, amount=100):
		setup_deposit_accounting(get_test_company())
		deposit = self._create_deposit(amount=amount)
		deposit.submit()
		deposit.record_payment("Cash")
		deposit.reload()
		return deposit

	def _retention_account(self):
		# Read from the company in production: patched so the test needs no custom field value
		account = frappe.db.get_value(
			"Account", {"company": get_test_company(), "root_type": "Income", "is_group": 0}
		)
		return patch.object(BookingDeposit, "get_retention_account", return_value=account), account

	def _entry_rows(self, journal_entry):
		return {
			(row.account, row.party or None): (row.debit_in_account_currency, row.credit_in_account_currency)
			for row in frappe.get_doc("Journal Entry", journal_entry).accounts
		}

	def test_lost_key_retains_the_whole_deposit(self):
		deposit = self._paid_deposit()
		retention, income_account = self._retention_account()
		with retention:
			deposit.close(retained_amount=100)

		deposit.reload()
		self.assertEqual(deposit.status, "Retained")
		self.assertEqual(deposit.retained_amount, 100)
		self.assertEqual(
			frappe.db.get_value("Journal Entry", deposit.refund_entry, "voucher_type"), "Journal Entry"
		)
		rows = self._entry_rows(deposit.refund_entry)
		self.assertEqual(rows[(income_account, None)], (0, 100))
		self.assertEqual(len(rows), 2)

	def test_damage_retains_part_and_refunds_the_rest_to_the_bank(self):
		deposit = self._paid_deposit()
		cash_account = frappe.get_doc("Mode of Payment", "Cash").get_company_default_account(deposit.company)
		retention, income_account = self._retention_account()
		with retention:
			deposit.close(retained_amount=30, refund_to="Bank", mode_of_payment="Cash")

		deposit.reload()
		self.assertEqual(deposit.status, "Partially Retained")
		rows = self._entry_rows(deposit.refund_entry)
		self.assertEqual(rows[(deposit.get_asset_account(), None)], (100, 0))
		self.assertEqual(rows[(income_account, None)], (0, 30))
		self.assertEqual(rows[(cash_account, None)], (0, 70))
		self.assertEqual(
			frappe.db.get_value("Journal Entry", deposit.refund_entry, "mode_of_payment"), "Cash"
		)

	def test_unpaid_rent_sets_the_deposit_off_on_the_customer_account(self):
		deposit = self._paid_deposit()
		deposit.close(refund_to="Customer")

		deposit.reload()
		self.assertEqual(deposit.status, "Refunded")
		receivable = get_party_account("Customer", deposit.customer, deposit.company)
		self.assertEqual(self._entry_rows(deposit.refund_entry)[(receivable, deposit.customer)], (0, 100))

	def test_closing_refuses_a_retained_amount_above_the_deposit(self):
		deposit = self._paid_deposit()
		with self.assertRaises(frappe.ValidationError):
			deposit.close(retained_amount=150)

		self.assertEqual(frappe.db.get_value("Booking Deposit", deposit.name, "status"), "Paid")

	def test_refund_to_the_bank_needs_a_mode_of_payment(self):
		deposit = self._paid_deposit()
		with self.assertRaises(frappe.ValidationError):
			deposit.close(refund_to="Bank")

	def test_retained_deposit_is_no_longer_held_and_cannot_be_cancelled(self):
		deposit = self._paid_deposit()
		retention, _account = self._retention_account()
		with retention:
			deposit.close(retained_amount=40, refund_to="Customer")

		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc("Booking Deposit", deposit.name).cancel()

	def test_print_heading_follows_the_deposit_status(self):
		html = get_print_format("Booking Deposit", frappe._dict(name="Booking Deposit", module="Bookings"))
		setup_deposit_accounting(get_test_company())
		deposit = self._create_deposit(amount=100)
		deposit.submit()
		self.assertIn("Security Deposit Request", frappe.render_template(html, {"doc": deposit}))

		deposit.record_payment("Cash", posting_date="2026-01-15")
		deposit.reload()
		receipt = frappe.render_template(html, {"doc": deposit})
		self.assertIn("Security Deposit Receipt", receipt)
		self.assertIn("Cash", receipt)

		deposit.close(mode_of_payment="Cash")
		deposit.reload()
		self.assertIn("Security Deposit Refund", frappe.render_template(html, {"doc": deposit}))

	def _deposit_account_balance(self, journal_entry, deposit_account):
		gl_entries = frappe.get_all(
			"GL Entry",
			filters={"voucher_no": journal_entry, "account": deposit_account, "is_cancelled": 0},
			fields=["debit", "credit"],
		)
		return sum(entry.debit - entry.credit for entry in gl_entries)
