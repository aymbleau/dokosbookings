# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import get_datetime

from bookings.bookings.doctype.booking_credit.booking_credit import (
	get_booking_credit_types_for_resource,
	get_booking_credits_for_customer,
	get_converted_qty,
)
from bookings.bookings.doctype.booking_credit_ledger.booking_credit_ledger import create_ledger_entry
from bookings.bookings.utils.customer import get_customer


class BookingCreditUsage(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		booking_credit_type: DF.Link
		customer: DF.Link | None
		customer_name: DF.Data | None
		datetime: DF.Datetime
		item: DF.Link | None
		resource_booking: DF.Link | None
		naming_series: DF.Literal["BOOK-CREDIT-USAGE-"]
		quantity: DF.Float
		uom: DF.Link | None
		user: DF.Link | None
	# end: auto-generated types

	def validate(self):
		if not self.customer:
			self.customer = get_customer(self.user)

	def on_submit(self):
		create_ledger_entry(
			**{
				"user": self.user,
				"customer": self.customer,
				"date": self.datetime,
				"credits": self.quantity * -1,
				"booking_credit_usage": self.name,
				"booking_credit_type": self.booking_credit_type,
			}
		)

	def before_cancel(self):
		if docname := frappe.db.exists(
			"Booking Credit Ledger", dict(booking_credit_usage=self.name, docstatus=1)
		):
			doc = frappe.get_doc("Booking Credit Ledger", docname)
			doc.flags.ignore_permissions = True
			doc.cancel()

	def on_trash(self):
		if docname := frappe.db.exists(
			"Booking Credit Ledger", dict(booking_credit_usage=self.name, docstatus=2)
		):
			doc = frappe.get_doc("Booking Credit Ledger", docname)
			doc.flags.ignore_permissions = True
			doc.delete()


def add_booking_credit_usage(doc, method):
	if not doc.party_type == "Customer":
		return

	if not doc.deduct_booking_credits:
		return

	if doc.status == "Cancelled":
		return

	if frappe.db.exists("Booking Credit Usage", {"resource_booking": doc.name, "docstatus": 1}):
		return

	# If the credits must be valid on the purchase date, so set the usage to today.
	used_on_datetime = get_datetime()
	assert used_on_datetime
	check_credits_valid_at_booking_date = frappe.db.get_single_value(
		"Booking Settings", "check_credits_valid_at_booking_date"
	)
	if check_credits_valid_at_booking_date:
		# If the credits must be valid at the date of the booking, set the date of the usage to the booking's start datetime.
		booking_start = get_datetime(doc.starts_on)
		assert booking_start
		used_on_datetime = booking_start

	bct = get_booking_credit_types_for_resource(doc.booking_resource, doc.uom)
	credit_type = None
	quantity = None
	fallback = None
	for bc in bct:
		available = get_booking_credits_for_customer(doc.party_name, bc)
		converted_qty = get_converted_qty(bc, doc.booking_resource, doc.uom)
		if available and available >= converted_qty:
			credit_type, quantity = bc, converted_qty
			break
		# Remember the first type that permits over-consumption, in case none has enough.
		# Over-consumption extends an existing credit account into the negative, so only fall
		# back when the customer already holds a credit of this type to carry the debt —
		# otherwise the booking proceeds without a deduction, as it did before.
		if (
			fallback is None
			and frappe.db.get_value("Booking Credit Type", bc, "allow_negative_balance")
			and frappe.db.exists(
				"Booking Credit",
				{"customer": doc.party_name, "booking_credit_type": bc, "status": "Active", "docstatus": 1},
			)
		):
			fallback = (bc, converted_qty)

	if credit_type is None and fallback:
		credit_type, quantity = fallback

	if credit_type is None:
		return

	usage = frappe.get_doc(
		{
			"doctype": "Booking Credit Usage",
			"datetime": used_on_datetime,
			"customer": doc.party_name,
			"quantity": quantity,
			"user": doc.user,
			"booking_credit_type": credit_type,
			"resource_booking": doc.name,
		}
	).insert(ignore_permissions=True)
	return usage.submit()


def cancel_booking_credit_usage(doc, method):
	for bcu in frappe.get_all(
		"Booking Credit Usage",
		filters={"resource_booking": doc.name},
		pluck="name",
	):
		bcu_doc = frappe.get_doc("Booking Credit Usage", bcu)
		bcu_doc.flags.ignore_permissions = True
		if bcu_doc.docstatus != 2:
			bcu_doc.cancel()
		bcu_doc.delete()
