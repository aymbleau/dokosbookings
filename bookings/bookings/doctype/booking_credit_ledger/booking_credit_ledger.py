# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder import Order
from frappe.query_builder.functions import Sum
from frappe.utils import cint, getdate


class BookingCreditLedger(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		booking_credit: DF.Link | None
		booking_credit_type: DF.Link
		booking_credit_usage: DF.Link | None
		credits: DF.Int
		customer: DF.Link
		customer_name: DF.Data | None
		date: DF.Datetime
		expiration_date: DF.Date | None
		item: DF.Link | None
		uom: DF.Link | None
		user: DF.Link | None
	# end: auto-generated types

	def on_submit(self):
		self.calculate_fifo_balance()

	def before_cancel(self):
		for child in frappe.get_all(
			"Booking Credit Ledger Allocation",
			filters={"booking_credit_ledger": self.name},
			fields=["parent", "name"],
		):
			parent_doc = frappe.get_doc("Booking Credit", child.parent)
			parent_doc.booking_credit_ledger_allocation = [
				c for c in parent_doc.get("booking_credit_ledger_allocation") if c.name != child.name
			]
			parent_doc.flags.ignore_permissions = True
			parent_doc.save()

	def calculate_fifo_balance(self):
		if self.booking_credit:
			return

		needed = cint(self.credits) * -1
		deductible = self.get_deductible_credits()
		available = sum(cint(bc.balance) for bc in deductible)

		# Validate everything before mutating any balance, so a rejected deduction leaves
		# the customer's credits untouched.
		holder = None
		if available < needed:
			# Not enough credits: block, unless the type allows the balance to go below zero.
			credit_type = frappe.db.get_value(
				"Booking Credit Type",
				self.booking_credit_type,
				["allow_negative_balance", "negative_balance_limit"],
				as_dict=True,
			)
			if not credit_type.allow_negative_balance:
				frappe.throw(_("Please add some booking credits before making a deduction"))

			self.check_negative_balance_limit(needed, cint(credit_type.negative_balance_limit))

			holder = self.get_negative_balance_holder()
			if not holder:
				frappe.throw(
					_("Create a booking credit for this customer before its balance can go negative")
				)

		# Consume the available credits FIFO, then push any shortfall onto the holder so its
		# balance goes below zero.
		remaining = needed
		for bc in deductible:
			remaining = self.set_fifo_balance(bc, remaining)
			if not remaining:
				break
		if remaining and holder:
			self.set_fifo_balance(holder, remaining, allow_negative=True)

	def check_negative_balance_limit(self, needed, limit):
		"""Block the deduction if it would take the balance past the type's credit limit."""
		if not limit:
			return  # 0 means no limit (unlimited overdraft)

		projected = self.get_net_balance() - needed
		if projected < -limit:
			frappe.throw(
				_(
					"This booking would bring the {0} balance to {1}, below the allowed credit limit of -{2}."
				).format(frappe.bold(self.booking_credit_type), projected, limit)
			)

	def active_credits_query(self):
		"""Base query for the customer's active, in-date credits of this ledger's type."""
		booking_credit = frappe.qb.DocType("Booking Credit")
		query = (
			frappe.qb.from_(booking_credit)
			.where(booking_credit.customer == self.customer)
			.where(booking_credit.booking_credit_type == self.booking_credit_type)
			.where(booking_credit.status == "Active")
			.where(booking_credit.docstatus == 1)
			.where(booking_credit.date <= getdate(self.date))
			.where(
				(booking_credit.expiration_date.isnull())
				| (booking_credit.expiration_date >= getdate(self.date))
			)
		)
		if self.user:
			query = query.where(
				booking_credit.user.isnull()
				| (booking_credit.user == "")
				| (booking_credit.user == self.user)
			)
		else:
			query = query.where(booking_credit.user.isnull() | (booking_credit.user == ""))
		return booking_credit, query

	def get_deductible_credits(self):
		"""Active credits with a positive balance, oldest expiry first (FIFO)."""
		booking_credit, query = self.active_credits_query()
		return (
			query.select(booking_credit.name, booking_credit.balance)
			.where(booking_credit.balance > 0.0)
			.orderby(booking_credit.expiration_date)
			.orderby(booking_credit.date)
		).run(as_dict=True)

	def get_negative_balance_holder(self):
		"""Most recent active credit of this type, used to carry an over-consumed balance.

		Unlike ``get_deductible_credits`` this ignores the balance so a fully consumed
		credit can still absorb the shortfall and go negative.
		"""
		booking_credit, query = self.active_credits_query()
		result = (
			query.select(booking_credit.name, booking_credit.balance)
			.orderby(booking_credit.date, order=Order.desc)
			.limit(1)
		).run(as_dict=True)
		return result[0] if result else None

	def get_net_balance(self):
		"""Sum of the customer's active balances of this type (may be negative)."""
		booking_credit, query = self.active_credits_query()
		result = query.select(Sum(booking_credit.balance)).run()
		return cint(result[0][0]) if result and result[0][0] is not None else 0

	def set_fifo_balance(self, booking_credit, credits_needed, allow_negative=False):
		# When over-consuming, allocate the full shortfall so the credit's balance goes below zero.
		usable_balance = (
			credits_needed if allow_negative else min(cint(booking_credit.balance), credits_needed)
		)

		doc = frappe.get_doc("Booking Credit", booking_credit.name)
		doc.append(
			"booking_credit_ledger_allocation",
			{"booking_credit_ledger": self.name, "allocation": usable_balance},
		)
		doc.flags.ignore_permissions = True
		doc.flags.ignore_links = True
		doc.flags.ignore_mandatory = True
		doc.save()

		return credits_needed - usable_balance


def create_ledger_entry(**kwargs):
	entry = frappe.get_doc(
		{
			"doctype": "Booking Credit Ledger",
		}
	)
	entry.update(kwargs)
	entry.insert(ignore_permissions=True)
	entry.submit()
