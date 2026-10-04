# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

from itertools import zip_longest

import frappe
from frappe import _
from frappe.model.docstatus import DocStatus
from frappe.model.document import Document
from frappe.utils import flt, nowdate


class BookingDeposit(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		amount: DF.Currency
		booking_contract: DF.Link | None
		company: DF.Link
		customer: DF.Link
		deposit_type: DF.Link | None
		naming_series: DF.Literal["BOOK-DEPOSIT-.YYYY.-"]
		payment_journal_entry: DF.Link | None
		posting_date: DF.Date | None
		refund_entry: DF.Link | None
		sales_order: DF.Link | None
		status: DF.Literal["Draft", "Requested", "Paid", "Refunded", "Cancelled"]
	# end: auto-generated types

	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("The deposit amount must be greater than 0"))

		# A draft deposit is charged at signature, but a submitted contract's text no longer changes
		if (
			self.docstatus == DocStatus.draft()
			and self.booking_contract
			and frappe.db.get_value("Booking Contract", self.booking_contract, "docstatus")
			== DocStatus.submitted()
		):
			frappe.throw(
				_(
					"Contract {0} is submitted: add the deposit from the contract, it will be paid on its own."
				).format(self.booking_contract)
			)

	def on_submit(self):
		self.set_status("Requested")

	def before_cancel(self):
		if self.status == "Refunded":
			frappe.throw(
				_(
					"Deposit {0} was refunded with {1}. Post a correcting journal entry instead of cancelling it."
				).format(self.name, self.refund_entry)
			)

		if (
			self.sales_order
			and frappe.db.get_value("Sales Order", self.sales_order, "docstatus") == DocStatus.submitted()
		):
			frappe.throw(
				_("Deposit {0} is charged on sales order {1}. Cancel the order first.").format(
					self.name, self.sales_order
				)
			)

	def on_cancel(self):
		if self.payment_journal_entry:
			frappe.get_doc("Journal Entry", self.payment_journal_entry).cancel()

		self.set_status("Cancelled")

	def set_status(self, status=None):
		if status:
			self.db_set("status", status)

	@frappe.whitelist()
	def record_payment(self, mode_of_payment: str, posting_date: str | None = None):
		self.check_permission("write")
		if self.sales_order:
			frappe.throw(
				_("Deposit {0} is paid with the invoice of sales order {1}").format(
					self.name, self.sales_order
				)
			)

		if self.status != "Requested":
			frappe.throw(
				_("Only a requested deposit can be paid. Deposit {0} is {1}.").format(
					self.name, _(self.status)
				)
			)

		journal_entry = self.make_journal_entry(
			debit_account=self.get_mode_of_payment_account(mode_of_payment),
			credit_account=self.get_asset_account(),
			posting_date=posting_date,
		)
		self.db_set("payment_journal_entry", journal_entry)
		self.set_status("Paid")

	@frappe.whitelist()
	def trigger_refund(self, mode_of_payment: str, posting_date: str | None = None):
		self.check_permission("write")
		if self.status != "Paid":
			frappe.throw(
				_("Only a paid deposit can be refunded. Deposit {0} is {1}.").format(
					self.name, _(self.status)
				)
			)

		journal_entry = self.make_journal_entry(
			debit_account=self.get_asset_account(),
			credit_account=self.get_mode_of_payment_account(mode_of_payment),
			posting_date=posting_date,
		)
		self.db_set("refund_entry", journal_entry)
		self.set_status("Refunded")

	def make_journal_entry(self, debit_account, credit_account, posting_date=None):
		journal_entry = frappe.new_doc("Journal Entry")
		journal_entry.voucher_type = "Bank Entry"
		journal_entry.company = self.company
		journal_entry.posting_date = posting_date or nowdate()
		journal_entry.extend(
			"accounts",
			[
				{"account": debit_account, "debit_in_account_currency": self.amount},
				{"account": credit_account, "credit_in_account_currency": self.amount},
			],
		)

		journal_entry.cheque_no = self.name
		journal_entry.cheque_date = journal_entry.posting_date
		journal_entry.insert()
		journal_entry.submit()

		return journal_entry.name

	def get_mode_of_payment_account(self, mode_of_payment):
		mop = frappe.get_doc("Mode of Payment", mode_of_payment)
		if bank_account := mop.get_company_default_account(self.company):
			return bank_account

		frappe.throw(
			_("Please add a default account for company {0} in mode of payment {1}").format(
				self.company, mode_of_payment
			)
		)

	def get_asset_account(self):
		if booking_deposit_account := frappe.db.get_value("Company", self.company, "booking_deposit_account"):
			return booking_deposit_account

		frappe.throw(_("Please add a booking deposit account in company {0}").format(self.company))


def get_charged_deposits(doc):
	deposit_account = frappe.db.get_value("Company", doc.company, "booking_deposit_account")
	# Each row names its deposit's type: a type renamed since the order was placed leaves it untyped.
	# A row set to zero by hand waives its deposit.
	deposit_types = {
		get_deposit_description(name): name for name in frappe.get_all("Booking Deposit Type", pluck="name")
	}
	return [
		frappe._dict(deposit_type=deposit_types.get(row.description), amount=row.tax_amount)
		for row in doc.taxes
		if row.account_head == deposit_account and flt(row.tax_amount) > 0
	]


def get_deposit_description(deposit_type):
	label = _("Booking Deposit")
	if not deposit_type:
		return label
	# The default type of migrated sites is named "Dépôt de garantie" in French, as is the label
	if label.lower() in deposit_type.lower():
		return deposit_type

	return _("Booking Deposit - {0}").format(deposit_type)


def set_deposit_taxes(doc, deposits):
	booking_deposit_account = frappe.db.get_value("Company", doc.company, "booking_deposit_account")
	if not booking_deposit_account:
		return

	# Update the rows in place: a row taxed "On Previous Row Total" points at its neighbour by position
	deposit_rows = [row for row in doc.taxes if row.account_head == booking_deposit_account]
	for row, deposit in zip_longest(deposit_rows, deposits):
		if not deposit:
			doc.remove(row)
			continue

		values = {
			"charge_type": "Actual",
			"account_head": booking_deposit_account,
			"description": get_deposit_description(deposit.deposit_type),
			"tax_amount": deposit.amount,
		}
		if row:
			row.update(values)
		else:
			doc.append("taxes", values)

	doc.run_method("calculate_taxes_and_totals")


def mark_deposits_paid(sales_orders):
	if not sales_orders:
		return

	# By name: a set_value on filters clears the whole doctype's document cache, on every invoice payment
	for deposit in frappe.get_all(
		"Booking Deposit",
		filters={"sales_order": ("in", list(sales_orders)), "docstatus": 1, "status": "Requested"},
		pluck="name",
	):
		frappe.db.set_value("Booking Deposit", deposit, "status", "Paid")
