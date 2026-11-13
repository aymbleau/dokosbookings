# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

from itertools import zip_longest

import frappe
from frappe import _
from frappe.model.docstatus import DocStatus
from frappe.model.document import Document
from frappe.utils import flt, nowdate

# A closed deposit is no longer held: its closing entry gave it back, kept it, or both
CLOSED_STATUSES = ("Refunded", "Partially Retained", "Retained")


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
		retained_amount: DF.Currency
		sales_order: DF.Link | None
		status: DF.Literal[
			"Draft", "Requested", "Paid", "Refunded", "Partially Retained", "Retained", "Cancelled"
		]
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
		if self.status in CLOSED_STATUSES:
			frappe.throw(
				_(
					"Deposit {0} was closed with {1}. Post a correcting journal entry instead of cancelling it."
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
			credits=[{"account": self.get_asset_account(), "amount": self.amount}],
			posting_date=posting_date,
			mode_of_payment=mode_of_payment,
		)
		self.db_set("payment_journal_entry", journal_entry)
		self.set_status("Paid")

	@frappe.whitelist()
	def trigger_refund(self, mode_of_payment: str, posting_date: str | None = None):
		self.close(mode_of_payment=mode_of_payment, posting_date=posting_date)

	@frappe.whitelist()
	def close(
		self,
		retained_amount: float = 0,
		refund_to: str = "Bank",
		mode_of_payment: str | None = None,
		posting_date: str | None = None,
	):
		"""Close a paid deposit: keep `retained_amount` and give the rest back.

		The rest goes to the bank, or to the customer's account to settle unpaid invoices.
		"""
		self.check_permission("write")
		if self.status != "Paid":
			frappe.throw(
				_("Only a paid deposit can be closed. Deposit {0} is {1}.").format(self.name, _(self.status))
			)

		retained_amount = flt(retained_amount, self.precision("amount"))
		if retained_amount < 0 or retained_amount > flt(self.amount):
			frappe.throw(_("The retained amount must be between 0 and the deposit amount"))

		if refund_to not in ("Bank", "Customer"):
			frappe.throw(_("The rest of the deposit is refunded to the bank or to the customer account"))

		rest = flt(flt(self.amount) - retained_amount, self.precision("amount"))
		credits = []
		if retained_amount:
			credits.append({"account": self.get_retention_account(), "amount": retained_amount})
		if rest and refund_to == "Customer":
			credits.append(
				{
					"account": self.get_customer_account(),
					"party_type": "Customer",
					"party": self.customer,
					"amount": rest,
				}
			)
		elif rest:
			if not mode_of_payment:
				frappe.throw(_("Select the mode of payment of the refund"))
			credits.append({"account": self.get_mode_of_payment_account(mode_of_payment), "amount": rest})

		journal_entry = self.make_journal_entry(
			debit_account=self.get_asset_account(),
			credits=credits,
			posting_date=posting_date,
			mode_of_payment=mode_of_payment if rest and refund_to == "Bank" else None,
		)
		self.db_set({"refund_entry": journal_entry, "retained_amount": retained_amount})
		if not rest:
			self.set_status("Retained")
		elif retained_amount:
			self.set_status("Partially Retained")
		else:
			self.set_status("Refunded")

	def make_journal_entry(self, debit_account, credits, posting_date=None, mode_of_payment=None):
		journal_entry = frappe.new_doc("Journal Entry")
		# A deposit kept or set off against the customer's invoices moves no money
		journal_entry.voucher_type = "Bank Entry" if mode_of_payment else "Journal Entry"
		journal_entry.company = self.company
		journal_entry.posting_date = posting_date or nowdate()
		journal_entry.mode_of_payment = mode_of_payment
		journal_entry.append("accounts", {"account": debit_account, "debit_in_account_currency": self.amount})
		for credit in credits:
			amount = credit.pop("amount")
			journal_entry.append("accounts", {**credit, "credit_in_account_currency": amount})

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

	def get_retention_account(self):
		if retention_account := frappe.db.get_value(
			"Company", self.company, "booking_deposit_retention_account"
		):
			return retention_account

		frappe.throw(_("Please add a retained deposit account in company {0}").format(self.company))

	def get_customer_account(self):
		from erpnext.accounts.party import get_party_account

		return get_party_account("Customer", self.customer, self.company)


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


def get_deposit_print_details(deposit) -> dict:
	"""What the deposit's print format shows besides the deposit's own fields.

	Exposed to Jinja: a template could name any deposit, so it checks the reader can see it.
	"""
	name = deposit if isinstance(deposit, str) else deposit.get("name")
	if not frappe.has_permission("Booking Deposit", "read", name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	deposit = frappe.get_doc("Booking Deposit", name)
	details = frappe._dict(
		heading=get_print_heading(deposit.status),
		customer_name=frappe.db.get_value("Customer", deposit.customer, "customer_name"),
		currency=frappe.get_cached_value("Company", deposit.company, "default_currency"),
	)
	if deposit.payment_journal_entry:
		details.payment = get_entry_details(deposit.payment_journal_entry)
	elif deposit.sales_order and deposit.status != "Requested":
		# A deposit charged on an order is settled by the order's first invoice
		details.invoice = frappe.db.get_value(
			"Sales Invoice Item",
			{"sales_order": deposit.sales_order, "docstatus": 1},
			"parent",
			order_by="creation asc",
		)
	if deposit.refund_entry:
		details.closing = get_entry_details(deposit.refund_entry)
		details.refunded_amount = flt(deposit.amount) - flt(deposit.retained_amount)
		details.refunded_to_customer = frappe.db.exists(
			"Journal Entry Account",
			{
				"parent": deposit.refund_entry,
				"party_type": "Customer",
				"credit_in_account_currency": (">", 0),
			},
		)

	return details


def get_entry_details(journal_entry):
	return frappe.db.get_value(
		"Journal Entry", journal_entry, ["posting_date", "mode_of_payment"], as_dict=True
	)


def get_print_heading(status):
	# The document handed to the customer follows the deposit's life: a request, a receipt, a refund
	headings = {
		"Requested": _("Security Deposit Request"),
		"Paid": _("Security Deposit Receipt"),
		"Refunded": _("Security Deposit Refund"),
		"Partially Retained": _("Security Deposit Closing Statement"),
		"Retained": _("Security Deposit Closing Statement"),
	}
	return headings.get(status, _("Security Deposit"))
