# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import nowdate
from frappe.model.document import Document

from erpnext.accounts.party import get_party_account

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

	def on_submit(self):
		self.set_status("Requested")

	def on_cancel(self):
		self.set_status("Cancelled")

	def set_status(self, status=None):
		if status:
			self.db_set("status", status)

	@frappe.whitelist()
	def trigger_refund(self, mode_of_payment):

		mop = frappe.get_doc("Mode of Payment", mode_of_payment)
		bank_account = mop.get_company_default_account(self.company)
		if not bank_account:
			frappe.throw(_("Please add a default account for company {0} in mode of payment {1}").format(self.company, mode_of_payment))

		journal_entry = frappe.new_doc("Journal Entry")
		journal_entry.voucher_type = "Bank Entry"
		journal_entry.append("accounts", {
			"account": self.get_asset_account(),
			"debit_in_account_currency": self.amount,
		})


		journal_entry.append("accounts", {
			"account": bank_account,
			"credit_in_account_currency": self.amount,
		})

		journal_entry.cheque_no = self.name
		journal_entry.cheque_date = nowdate()
		journal_entry.insert()
		journal_entry.submit()

		self.db_set("refund_entry", journal_entry.name)
		self.set_status("Refunded")

	def get_asset_account(self):
		if booking_deposit_account := frappe.db.get_value("Company", self.company, "booking_deposit_account"):
			return booking_deposit_account

		frappe.throw(_("Please add a booking deposit account in company {0}").format(self.company))

	def get_debtor_account(self):
		if debtor_account := get_party_account(
			party_type="Customer",
			party=self.customer,
			company=self.company,
		):
			return debtor_account

		frappe.throw(_("Please add a debtor account for customer {0} and company {1}").format(self.customer, self.company))


def add_deposit_to_transaction(doc, amount=None):
	if booking_deposit_account := frappe.db.get_value("Company", doc.company, "booking_deposit_account"):
		deposit_amount = frappe.db.get_value("Booking Deposit", doc.booking_deposit, "amount") if hasattr(doc, "booking_deposit") and not amount else amount
		if not [row for row in doc.taxes if row.account_head == booking_deposit_account]:
			doc.append("taxes", {
				"charge_type": "Actual",
				"account_head": booking_deposit_account,
				"description": _("Booking Deposit"),
				"tax_amount": deposit_amount
			})

		else:
			for row in doc.taxes:
				if row.account_head == booking_deposit_account:
					row.tax_amount = deposit_amount

		doc.run_method("calculate_taxes_and_totals")

def remove_deposit_from_transaction(doc, amount):
	if booking_deposit_account := frappe.db.get_value("Company", doc.company, "booking_deposit_account"):
		for row in doc.taxes:
			if row.account_head == booking_deposit_account:
				if row.tax_amount > amount:
					row.tax_amount = row.tax_amount - amount
				else:
					doc.remove(row)

		doc.run_method("calculate_taxes_and_totals")