# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

from collections import defaultdict

import frappe
from erpnext.controllers.status_updater import StatusUpdater
from frappe.utils import add_to_date, cint, flt, get_datetime, getdate, now_datetime, nowdate

from bookings.bookings.doctype.booking_credit_ledger.booking_credit_ledger import create_ledger_entry
from bookings.bookings.utils.customer import get_customer


class BookingCredit(StatusUpdater):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_credit_ledger_allocation.booking_credit_ledger_allocation import (
			BookingCreditLedgerAllocation,
		)

		allocation_rule: DF.Link | None
		amended_from: DF.Link | None
		balance: DF.Int
		booking_credit_ledger_allocation: DF.Table[BookingCreditLedgerAllocation]
		booking_credit_type: DF.Link
		customer: DF.Link | None
		customer_name: DF.Data | None
		date: DF.Date
		expiration_date: DF.Date | None
		is_expired: DF.Check
		item: DF.Link | None
		naming_series: DF.Literal["BOOK-CREDIT-"]
		quantity: DF.Int
		sales_invoice: DF.Link | None
		status: DF.Literal["Draft", "Active", "Expired", "Cancelled", "Consumed"]
		subscription: DF.Link | None
		uom: DF.Link | None
		user: DF.Link | None
	# end: auto-generated types

	def validate(self):
		if not self.customer:
			self.customer = get_customer(self.user)

		self.set_expiration_date()
		self.set_balance()
		self.set_status()

	def before_update_after_submit(self):
		self.set_balance()

	def set_expiration_date(self):
		if not self.expiration_date:
			validity = frappe.db.get_value("Booking Credit Type", self.booking_credit_type, "validity")
			if validity:
				self.expiration_date = add_to_date(self.date, seconds=cint(validity))

	def before_submit(self):
		self.balance = self.quantity

	def on_submit(self):
		ledger_entry = {
			"user": self.user,
			"customer": self.customer,
			"date": self.date,
			"credits": self.quantity,
			"booking_credit": self.name,
			"expiration_date": self.expiration_date,
			"booking_credit_type": self.booking_credit_type,
		}

		create_ledger_entry(**ledger_entry)
		self.check_if_expired(frappe._dict(**ledger_entry, name=self.name))
		self.set_status(update=True)

	def check_if_expired(self, ledger_entry):
		if (
			self.expiration_date
			and get_datetime(self.expiration_date) < now_datetime()
			and not self.is_expired
		):
			_process_expired_booking_entry(ledger_entry)
			self.reload()

	def on_cancel(self):
		doc = frappe.get_doc(
			"Booking Credit Ledger",
			dict(booking_credit=self.name, booking_credit_usage=["is", "not set"], docstatus=1),
		)
		doc.flags.ignore_permissions = True
		doc.cancel()
		self.set_status(update=True)

		for bcl in frappe.get_all(
			"Booking Credit Ledger",
			filters=dict(booking_credit=self.name, booking_credit_usage=["is", "set"], docstatus=1),
		):
			bcl_doc = frappe.get_doc("Booking Credit Ledger", bcl)
			bcl_doc.booking_credit = None
			bcl_doc.run_method("calculate_fifo_balance")

	def set_balance(self):
		self.balance = cint(self.quantity) - sum(
			[a.allocation for a in self.booking_credit_ledger_allocation]
		)

	def get_status(self):
		# The shared status_map only recognises Active for balance > 0, so an over-consumed
		# (negative) balance would fall through to "Draft" and silently drop out of every
		# "status == Active" query the balance relies on. Keep such a credit Active so its
		# debt keeps counting until it is repaid or expires.
		if self.docstatus == 1 and not self.is_expired and cint(self.balance) < 0:
			return {"status": "Active"}
		return super().get_status()


def add_booking_credits(doc, method):
	"""Adds booking credits from a validated sales invoice"""
	if not frappe.db.exists("Booking Credit Type", dict(disabled=0)):
		return

	_add_booking_credits(doc)


def _add_booking_credits(doc):
	grouped_items = defaultdict(lambda: defaultdict(float))
	for item in doc.get("items"):
		grouped_items[item.item_code][item.uom] += flt(item.qty)

	for grouped_item in grouped_items:
		for uom in grouped_items[grouped_item]:
			if credit_type := frappe.get_cached_value(
				"Booking Credit Type",
				dict(item=grouped_item, uom=uom, disabled=0),
				["credits", "name"],
				as_dict=True,
			):
				booking_credit = frappe.get_doc(
					{
						"doctype": "Booking Credit",
						"date": doc.posting_date,  # TODO: See how to implement delayed date
						"customer": doc.customer,
						"quantity": flt(grouped_items[grouped_item][uom]) * cint(credit_type.credits),
						"sales_invoice": doc.name,
						"booking_credit_type": credit_type.name,
					}
				)
				booking_credit.flags.ignore_permissions = True
				booking_credit.insert()
				booking_credit.submit()


def automatic_booking_credit_allocation(subscription, method=None):
	for rule in frappe.get_all(
		"Booking Credit Allocation Rule", filters={"subscription": subscription.name, "docstatus": 1}
	):
		frappe.get_doc("Booking Credit Allocation Rule", rule.name).run_method("process")


@frappe.whitelist()
def get_balance(customer, booking_credit_type=None, user=None, date=None):
	"""Returns the booking credit balance for a specific customer and/or user.

	:param customer: id of the customer
	:param booking_credit_type: id of a specific booking credit type
	:param user: id of a user --> Must be linked to the customer provided
	:param date: date of the balance
	"""

	if not date:
		date = nowdate()

	# Include non-zero balances rather than only positive ones so that an over-consumed
	# (negative) balance nets against the customer's other active credits of the same type.
	filters = {
		"customer": customer,
		"balance": ("!=", 0.0),
		"status": "Active",
		"docstatus": 1,
		"date": ("<=", date),
	}

	if booking_credit_type:
		filters["booking_credit_type"] = booking_credit_type

	if user:
		filters["user"] = user

	balance = frappe.get_all(
		"Booking Credit",
		filters=filters,
		fields=["balance", "booking_credit_type"],
	)

	result = defaultdict(int)
	for bal in balance:
		result[bal.booking_credit_type] += bal.balance

	return result


def process_expired_booking_credits():
	expired_entries = frappe.get_all(
		"Booking Credit",
		filters=[
			["is_expired", "=", 0],
			["expiration_date", "is", "set"],
			["expiration_date", "<", getdate()],
			["docstatus", "=", 1],
			# Keep over-consumed (negative) credits active past their validity: expiring one
			# would drop its debt out of every balance query and silently forgive it. The
			# debt stays until it is offset by future credit grants.
			["balance", ">=", 0],
		],
	)
	for expired_entry in expired_entries:
		doc = frappe.get_doc("Booking Credit", expired_entry.name)
		doc.db_set("is_expired", 1)
		doc.set_status(update=True, update_modified=False)


def _process_expired_booking_entry(balance_entry):
	entry = {x: balance_entry[x] for x in balance_entry if x != "name"}
	create_ledger_entry(**entry)
	frappe.db.set_value("Booking Credit", balance_entry.name, "is_expired", 1)
	frappe.db.set_value("Booking Credit", balance_entry.name, "status", "Expired")


def get_booking_credit_types_for_resource(booking_resource, uom):
	bct = frappe.qb.DocType("Booking Credit Type")
	bctc = frappe.qb.DocType("Booking Credit Type Conversions")
	return (
		frappe.qb.from_(bct)
		.inner_join(bctc)
		.on(bct.name == bctc.parent)
		.select(bct.name)
		.where(bct.disabled == 0)
		.where(bctc.uom == uom)
		.where(bctc.booking_resource == booking_resource)
	).run(pluck=True)


def get_booking_credits_for_customer(customer, booking_credit_type=None, date=None):
	if not date:
		date = nowdate()
	filters = {"customer": customer, "status": "Active", "date": ("<=", date)}

	if booking_credit_type:
		filters["booking_credit_type"] = booking_credit_type

	return sum(frappe.db.get_all("Booking Credit", filters=filters, pluck="balance"))


def get_converted_qty(booking_credit_type, booking_resource, uom):
	return frappe.db.get_value(
		"Booking Credit Type Conversions",
		{"parent": booking_credit_type, "booking_resource": booking_resource, "uom": uom},
		"credits",
	)


@frappe.whitelist()
def has_booking_credits(customer, booking_credit_type=None):
	filters = {"customer": customer, "status": "Active"}
	if booking_credit_type:
		filters["booking_credit_type"] = booking_credit_type

	return bool(frappe.db.get_all("Booking Credit", filters=filters, limit=1))


@frappe.whitelist(allow_guest=True)
def get_booking_credits_by_resource(booking_resource, uom):
	if frappe.session.user == "Guest":
		return 0.0

	customer = get_customer(frappe.session.user)
	if not customer:
		return 0.0

	booking_credit_types = get_booking_credit_types_for_resource(booking_resource, uom)
	result = 0.0
	for booking_credit_type in booking_credit_types:
		result += get_booking_credits_for_customer(customer, booking_credit_type)

	return result
