# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt


from typing import TYPE_CHECKING

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, add_years, cint, get_datetime, getdate, nowdate

if TYPE_CHECKING:
	from erpnext.accounts.doctype.subscription.subscription import Subscription

class BookingCreditAllocationRule(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		booking_contract: DF.Link | None
		booking_credit_type: DF.Link
		customer: DF.Link
		expiration_days: DF.Int
		naming_series: DF.Literal["BCAR-.YYYY.-"]
		quantity: DF.Int
		recurrence: DF.Literal["Once", "Every Day", "Every Week", "Every Month", "Every 3 Months", "Every Billing Period"]
		start_date: DF.Date
		subscription: DF.Link | None
		user: DF.Link | None
	# end: auto-generated types

	def validate(self):
		if self.subscription:
			subscription_customer = frappe.db.get_value("Subscription", self.subscription, "customer")
			if self.customer != subscription_customer:
				self.customer = subscription_customer

	def on_submit(self):
		self.process()

	def process(self):
		date = None
		if last_generated_credit := self.get_last_credit_for_customer():
			date = last_generated_credit[0].date

		if not self.credits_are_due(date):
			return

		booking_credit = frappe.get_doc(
			{
				"doctype": "Booking Credit",
				"date": nowdate(),
				"customer": self.customer,
				"quantity": cint(self.quantity),
				"subscription": self.subscription,
				"expiration_date": add_days(nowdate(), self.expiration_days) if self.expiration_days else None,
				"booking_credit_type": self.booking_credit_type,
				"allocation_rule": self.name
			}
		)
		booking_credit.flags.ignore_permissions = True
		booking_credit.insert()
		booking_credit.submit()


	def credits_are_due(self, date=None):
		from dateutil import rrule

		if self.recurrence == "Once":
			return False if date else True

		if self.subscription and self.recurrence == "Every Billing Period":
			current_invoice_start = frappe.db.get_value("Subscription", self.subscription, "current_invoice_start")
			if getdate() != getdate(current_invoice_start):
				return False
			if date is None:
				return True
			return getdate(date) != getdate()

		frequency = None
		recurrence_interval = 1
		if self.recurrence == "Every Day":
			frequency = rrule.DAILY

		elif self.recurrence == "Every Week":
			frequency = rrule.WEEKLY

		elif self.recurrence == "Every Month":
			frequency = rrule.MONTHLY

		elif self.recurrence == "Every 3 Months":
			frequency = rrule.MONTHLY
			recurrence_interval = 3

		if not frequency:
			return

		if self.subscription:
			subscription_details: Subscription = frappe.db.get_value("Subscription", self.subscription, ["start", "cancellation_date", "current_invoice_end"], as_dict=True) # type: ignore
			end_date = getdate(subscription_details.cancellation_date or subscription_details.current_invoice_end)
		elif self.booking_contract:
			# `contract_end_date` is set both for fixed-duration contracts (computed on validate)
			# and for terminated ones (set to the termination date), so its presence is what bounds
			# the recurrence. Open-ended contracts have none and fall back to a rolling horizon.
			contract_end_date = frappe.db.get_value("Booking Contract", self.booking_contract, "contract_end_date")
			end_date = getdate(contract_end_date) if contract_end_date else add_years(getdate(), 2)
		else:
			end_date = add_years(getdate(), 2) # type: ignore

		possible_dates = [
			getdate(x)
			for x in rrule.rrule(
				frequency, interval=recurrence_interval, dtstart=get_datetime(self.start_date), until=get_datetime(end_date)
			)
		]

		if getdate() not in possible_dates:
			return False

		# No previous credit: always due if today matches a recurrence date
		if date is None:
			return True

		# Previous credit exists: only due if it wasn't already created today
		return getdate(date) != getdate()


	def get_last_credit_for_customer(self):
		filters = {"customer": self.customer, "booking_credit_type": self.booking_credit_type, "docstatus": 1, "allocation_rule": self.name}

		return frappe.get_all(
			"Booking Credit", filters=filters, fields=["name", "date"], order_by="date DESC", limit=1
		)


@frappe.whitelist()
def create_update_booking_credit_allocation_rule(data, docname=None):
	if docname:
		doc = frappe.get_doc("Booking Credit Allocation Rule", docname)
	else:
		doc = frappe.new_doc("Booking Credit Allocation Rule")

	doc.update(frappe.parse_json(data))
	doc.save()

	# A contract submits its own rules once it is signed. A rule owned by anything else
	# has no such trigger, so it must be submitted here or it would never allocate:
	# only submitted rules are picked up by `automatic_booking_credit_allocation`.
	if doc.docstatus.is_draft() and not doc.booking_contract:
		doc.submit()

	return doc


@frappe.whitelist()
def delete_booking_credit_allocation_rule(docname):
	doc = frappe.get_doc("Booking Credit Allocation Rule", docname)

	# Cancelling keeps the credits already granted by the rule; deleting a submitted rule
	# would orphan them.
	if doc.docstatus.is_submitted():
		doc.ignore_linked_doctypes = ("Booking Credit",)
		return doc.cancel()

	return frappe.delete_doc("Booking Credit Allocation Rule", docname)
