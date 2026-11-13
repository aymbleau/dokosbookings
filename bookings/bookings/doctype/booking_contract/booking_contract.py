# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

from contextlib import contextmanager
from typing import TYPE_CHECKING

import frappe
from erpnext.accounts.doctype.payment_request.payment_request import run_as_administrator
from erpnext.accounts.party import complete_contact_details
from erpnext.controllers.website_list_for_contact import get_customers_suppliers
from frappe import _
from frappe.model.docstatus import DocStatus
from frappe.model.naming import append_number_if_name_exists
from frappe.utils import (
	add_days,
	add_months,
	flt,
	format_date,
	getdate,
	month_diff,
	now_datetime,
	nowdate,
	squoted,
)
from frappe.website.website_generator import WebsiteGenerator

from bookings.bookings.doctype.booking_deposit.booking_deposit import CLOSED_STATUSES
from bookings.bookings.doctype.bookings_portal_permission.bookings_portal_permission import (
	grant_owner_permission,
)

if TYPE_CHECKING:
	from erpnext.accounts.doctype.subscription.subscription import Subscription
	from erpnext.selling.doctype.sales_order.sales_order import SalesOrder
	from frappe.contacts.doctype.contact.contact import Contact
	from frappe.core.doctype.user.user import User

	from bookings.bookings.doctype.booking_contract_type.booking_contract_type import BookingContractType
	from bookings.bookings.doctype.booking_deposit.booking_deposit import BookingDeposit


class BookingContract(WebsiteGenerator):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_contract_additional_item.booking_contract_additional_item import (
			BookingContractAdditionalItem,
		)
		from bookings.bookings.doctype.booking_contract_resources.booking_contract_resources import (
			BookingContractResources,
		)
		from bookings.bookings.doctype.booking_contract_services.booking_contract_services import (
			BookingContractServices,
		)

		additional_items: DF.Table[BookingContractAdditionalItem]
		address_display: DF.TextEditor | None
		amended_contract: DF.Link | None
		amended_from: DF.Link | None
		amendment_start_date: DF.Date | None
		company: DF.Link
		contact_person: DF.Link | None
		contract: DF.TextEditor | None
		contract_end_date: DF.Date | None
		contract_start_date: DF.Date
		contract_type: DF.Link
		customer: DF.Link
		customer_address: DF.Link
		deposit: DF.Currency
		email: DF.Data | None
		fixed_duration: DF.Check
		initial_contract_end_date: DF.Date | None
		minimum_duration: DF.Int
		naming_series: DF.Literal["BOOK-CONTRACT-.YYYY.-"]
		no_automatic_payment: DF.Check
		one_time_fees: DF.Currency
		print_format: DF.Link | None
		prior_notice: DF.Int
		recurring_rate: DF.Currency
		resources: DF.Table[BookingContractResources]
		route: DF.Data | None
		services: DF.Table[BookingContractServices]
		total_recurring_amount: DF.Currency
		signatory: DF.Link | None
		signature_checkbox: DF.Check
		signature_datetime: DF.Datetime | None
		status: DF.Literal[
			"Draft", "Pending", "Pending Signature", "Active", "Amended", "Terminated", "Cancelled"
		]
		termination_requested: DF.Check
	# end: auto-generated types

	website = frappe._dict(
		condition_field="status",
	)

	@property
	def deposit(self) -> float:
		# Virtual field: templates written for the former single `deposit` field still print it.
		# It is the amount held, so a closed deposit no longer counts.
		return sum(
			flt(deposit.amount) for deposit in self.get_deposits() if deposit.status not in CLOSED_STATUSES
		)

	def get_deposits(self):
		if self.is_new():
			return []

		# A deposit stays held across amendments, so every contract of the lineage shows them all
		return frappe.get_all(
			"Booking Deposit",
			filters={
				"booking_contract": ("in", self.get_contract_lineage()),
				"docstatus": ("!=", DocStatus.cancelled()),
			},
			# Another contract's drafts wait for its own signature: they are neither held nor printed here
			or_filters={"docstatus": DocStatus.submitted(), "booking_contract": self.name},
			fields=[
				"name",
				"deposit_type",
				"deposit_type.icon as icon",
				"amount",
				"status",
				"posting_date",
				"docstatus",
				"sales_order",
			],
			order_by="creation",
		)

	def get_contract_lineage(self) -> list[str]:
		"""The original contract followed by all its amendments.

		The subscription, sales orders and invoices of every contract in the lineage are
		linked to the original contract only."""
		root_contract = self.amended_contract or self.name
		amendments = frappe.get_all(
			"Booking Contract",
			filters={"amended_contract": root_contract},
			pluck="name",
			order_by="creation asc",
		)
		return [root_contract, *amendments]

	def get_current_amendment(self) -> str | None:
		"""The latest submitted amendment that replaced this original contract."""
		if self.amended_contract:
			return None

		return frappe.db.get_value(
			"Booking Contract",
			{"amended_contract": self.name, "docstatus": DocStatus.submitted()},
			"name",
			order_by="creation desc",
		)

	def onload(self):
		super().onload()
		if self.status == "Amended":
			self.set_onload("current_amendment", self.get_current_amendment())

		deposits = self.get_deposits()
		if sales_orders := {deposit.sales_order for deposit in deposits if deposit.sales_order}:
			# A deposit charged on an order is settled when the order's first invoice is paid.
			# Newest first, so the dict keeps each order's oldest invoice.
			invoice_by_order = dict(
				frappe.get_all(
					"Sales Invoice Item",
					filters={"sales_order": ("in", list(sales_orders)), "docstatus": 1},
					fields=["sales_order", "parent"],
					order_by="creation desc",
					as_list=True,
				)
			)
			for deposit in deposits:
				deposit.sales_invoice = invoice_by_order.get(deposit.sales_order)

		self.set_onload("deposits", deposits)

	def before_insert(self):
		self.route = None
		self.signature_datetime = None
		self.signatory = None
		self.signature = None
		self.signature_checkbox = 0
		self.contract = ""
		self.status = "Draft"

	def after_insert(self):
		self.create_credit_allocation_rules_from_type()
		self.create_draft_deposits_from_type()

	def create_draft_deposits_from_type(self):
		# A contract made from an order holds the deposits that order already charged
		if self.amended_contract or self.flags.deposits_charged_on_order or not self.contract_type:
			return

		for row in frappe.get_doc("Booking Contract Type", self.contract_type).deposits:
			deposit = self.make_deposit(row.deposit_type, row.amount)
			deposit.flags.ignore_permissions = True
			deposit.insert()

	def get_draft_deposits(self):
		return frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": self.name, "docstatus": DocStatus.draft()},
			pluck="name",
			# The order lists them as added
			order_by="creation",
		)

	def delete_draft_deposits(self):
		for deposit in self.get_draft_deposits():
			frappe.delete_doc("Booking Deposit", deposit, ignore_permissions=True)

	def validate(self):
		super().validate()
		self.validate_dates()
		self.get_template_pricing()
		self.validate_additional_items()
		self.get_email_address()
		self.write_contract()

	def validate_additional_items(self):
		self.total_recurring_amount = self.recurring_rate or 0

		if not self.additional_items:
			return

		billing_recurrence = frappe.db.get_value(
			"Booking Contract Type", self.contract_type, "billing_recurrence"
		)

		for row in self.additional_items:
			row.amount = (row.qty or 0) * (row.rate or 0)
			self.total_recurring_amount += row.amount

			is_recurring, item_label = frappe.db.get_value(
				"Item", row.item_code, ["is_recurring_item", "item_name"]
			) or (None, None)

			if not is_recurring:
				frappe.throw(
					_("Additional item {0} must be a recurring item.").format(item_label or row.item_code)
				)

			if billing_recurrence and not frappe.db.exists(
				"Item Recurrence Periods",
				{"parent": row.item_code, "recurrence_period": billing_recurrence},
			):
				frappe.throw(
					_("Additional item {0} is not available for the {1} billing recurrence.").format(
						item_label or row.item_code, billing_recurrence
					)
				)

	def autoname(self):
		if self.amended_contract:
			self.name = append_number_if_name_exists("Booking Contract", self.amended_contract)

	def make_route(self):
		return f"/bookings-ui/contract/{squoted(self.name or '')}"

	def validate_dates(self):
		if self.fixed_duration:
			if not self.contract_end_date:
				duration = (
					frappe.db.get_value("Booking Contract Type", self.contract_type, "contract_duration") or 1
				)
				self.contract_end_date = add_days(add_months(self.contract_start_date, duration), -1)  # type: ignore

			self.validate_from_to_dates("contract_start_date", "contract_end_date")

		if self.amended_contract:
			original_contract: BookingContract = frappe.db.get_value(
				"Booking Contract",
				self.amended_contract,
				["contract_end_date", "contract_start_date"],
				as_dict=True,
			)  # type: ignore
			if original_contract.contract_end_date and getdate(self.amendment_start_date) > getdate(
				original_contract.contract_end_date
			):  # type: ignore
				frappe.throw(_("The amendment start date should be before the original contract end date"))

			if original_contract.contract_start_date and getdate(self.amendment_start_date) < getdate(
				original_contract.contract_start_date
			):  # type: ignore
				frappe.throw(_("The amendment start date should be after the original contract start date"))

			self.contract_start_date = original_contract.contract_start_date
			self.contract_end_date = original_contract.contract_end_date

	def get_email_address(self):
		if (
			not self.email
			and self.customer
			and (primary_contact := get_customer_primary_contact(self.customer))
		):
			self.contact_person = primary_contact[0].name
			self.email = primary_contact[0].email_id

	def before_submit(self):
		if not self.email:
			frappe.throw(_("Please add a default email address in the contact associated with this contract"))

		self.link_customer_and_user(self.email)

		if self.get_draft_deposits() and not frappe.db.get_value(
			"Company", self.company, "booking_deposit_account"
		):
			frappe.throw(_("Please add a booking deposit account in company {0}").format(self.company))

		if not self.initial_contract_end_date:
			self.initial_contract_end_date = self.contract_end_date

		if self.signatory:
			self.status = "Active"
		else:
			self.status = "Pending"

	def write_contract(self):
		if self.amended_contract:
			if self.contract_type and (
				template := frappe.db.get_value(
					"Booking Contract Type", self.contract_type, "amendment_template"
				)
			):
				self.contract = frappe.render_template(template, {"doc": self})

		if not self.amended_contract or not self.contract:
			if self.contract_type and (
				template := frappe.db.get_value(
					"Booking Contract Type", self.contract_type, "contract_template"
				)
			):
				self.contract = frappe.render_template(template, {"doc": self})

	def get_signatory_email(self) -> str:
		"""Email of the contact allowed to sign: the fetched `email`, or the contact's own address
		for contracts saved before that field was filled."""
		if email := (self.email or "").strip():
			return email
		if self.contact_person:
			return (frappe.db.get_value("Contact", self.contact_person, "email_id") or "").strip()
		return ""

	def has_webform_permission(self):
		if frappe.session.user.lower() != self.get_signatory_email().lower():
			return False

		if frappe.form_dict.is_edit and (self.docstatus == DocStatus.cancelled() or self.signatory):
			return False

		return True

	def on_submit(self):
		self.submit_booking_credit_allocation_rules()

	def on_cancel(self):
		self.db_set("status", "Cancelled")
		self.ignore_linked_doctypes = ("Booking Deposit", "Sales Order")
		self.cancel_booking_credit_allocation_rules()
		self.delete_draft_deposits()

	def on_trash(self):
		self.delete_draft_deposits()

	def on_discard(self):
		self.delete_draft_deposits()

	def set_status(self):
		if self.docstatus == 2:
			self.db_set("status", "Cancelled")
		elif self.contract_end_date and getdate(self.contract_end_date) <= getdate(nowdate()):  # type: ignore
			self.db_set("status", "Terminated")

	def get_order_contact_details(self) -> dict[str, str]:
		"""Contact fields for the orders generated from this contract.

		Blank fields are returned as empty strings rather than left out: `set_missing_values`
		completes the ones still unset from the customer's default contact, who is often
		another person (#99). Contracts without a contact keep that fallback.
		"""
		if not self.contact_person:
			return {}

		contact_details = frappe._dict(contact_person=self.contact_person)
		complete_contact_details(contact_details)

		return {field: value or "" for field, value in contact_details.items()}

	def create_sales_order(self):
		if getdate(self.contract_end_date) < getdate(nowdate()):  # type: ignore
			# Signed after its end, the contract has no order to charge its drafts on
			self.delete_draft_deposits()
			return

		contract_type: BookingContractType = frappe.get_doc("Booking Contract Type", self.contract_type)  # type: ignore

		sales_order: SalesOrder = frappe.new_doc("Sales Order")  # type: ignore
		sales_order.customer = self.customer
		sales_order.update(self.get_order_contact_details())
		sales_order.delivery_date = self.amendment_start_date or self.contract_start_date
		sales_order.recurrence_period = contract_type.billing_recurrence
		sales_order.skip_delivery_note = True
		sales_order.booking_contract = self.amended_contract or self.name  # type: ignore
		sales_order.append(
			"items",
			{
				"qty": 1,
				"item_code": contract_type.recurring_billing_item,
				"rate": self.recurring_rate,
			},
		)

		if self.one_time_fees and contract_type.one_time_billing_item:
			sales_order.append(
				"items",
				{"qty": 1, "item_code": contract_type.one_time_billing_item, "rate": self.one_time_fees},
			)

		for additional_item in self.additional_items or []:
			sales_order.append(
				"items",
				{
					"qty": additional_item.qty,
					"item_code": additional_item.item_code,
					"rate": additional_item.rate,
				},
			)

		# The deposits added while the contract was a draft are charged on its first order
		draft_deposits = [frappe.get_doc("Booking Deposit", name) for name in self.get_draft_deposits()]
		# A cancelled order leaves its deposits to the next order (#196): it charges the unpaid ones
		orphan_deposits = self.get_deposits_of_cancelled_orders()
		sales_order.flags.booking_deposits = [
			*(deposit for deposit in orphan_deposits if deposit.status == "Requested"),
			*draft_deposits,
		]

		sales_order.flags.ignore_permissions = True
		sales_order.flags.trigger_sales_invoice_generation = True
		# The customer signs on the portal, without access to the accounts the order sets
		with ignore_account_permission():
			sales_order.run_method("set_missing_values")
			sales_order.run_method("set_taxes")
			sales_order.run_method("calculate_taxes_and_totals")
			sales_order.insert()
			for deposit in orphan_deposits:
				frappe.db.set_value("Booking Deposit", deposit.name, "sales_order", sales_order.name)
			for deposit in draft_deposits:
				deposit.sales_order = sales_order.name
				deposit.flags.ignore_permissions = True
				deposit.submit()
			sales_order.submit()

		# Amendment subscriptions carry the *original* contract, so the Subscription
		# after_insert hook cannot match this instance's rules by booking_contract.
		# Key the link on self.name so the amendment's own rules are wired to it (#186).
		sales_order.reload()
		if sales_order.subscription:
			for rule in link_credit_allocation_rules_to_subscription(self.name, sales_order.subscription):
				# Recover the first-period grant for recurrences that need the subscription
				# link at process time (e.g. "Every Billing Period"): an amendment's rule is
				# linked only now, after the subscription's creation-time processing ran.
				frappe.get_doc("Booking Credit Allocation Rule", rule).run_method("process")

	def get_deposits_of_cancelled_orders(self):
		"""Held deposits whose order was cancelled, as a cart order cancelled before the signature.

		Cancelling an order keeps its deposits for the order replacing it. The amount stays the one
		the contract text prints, even if the contract type changed since.
		"""
		deposits = frappe.get_all(
			"Booking Deposit",
			filters={
				"booking_contract": self.name,
				"docstatus": DocStatus.submitted(),
				"status": ("in", ("Requested", "Paid")),
				"sales_order": ("is", "set"),
			},
			fields=["name", "deposit_type", "amount", "status", "sales_order"],
			order_by="creation",
		)
		if not deposits:
			return []

		cancelled_orders = frappe.get_all(
			"Sales Order",
			filters={
				"name": ("in", list({deposit.sales_order for deposit in deposits})),
				"docstatus": DocStatus.cancelled(),
			},
			pluck="name",
		)
		return [deposit for deposit in deposits if deposit.sales_order in cancelled_orders]

	def make_deposit(self, deposit_type, amount, posting_date=None, sales_order=None) -> "BookingDeposit":
		return frappe.get_doc(
			{
				"doctype": "Booking Deposit",
				"company": self.company,
				"customer": self.customer,
				"deposit_type": deposit_type,
				"amount": amount,
				"booking_contract": self.name,
				"sales_order": sales_order,
				"posting_date": posting_date or self.contract_start_date,
			}
		)  # type: ignore

	def create_deposits(self, deposits, sales_order):
		for row in deposits:
			deposit = self.make_deposit(row.deposit_type, row.amount, sales_order=sales_order)
			deposit.docstatus = DocStatus.submitted()
			deposit.flags.ignore_permissions = True
			deposit.insert()

	@frappe.whitelist()
	def add_deposits(
		self,
		deposit_type: str,
		amount: float,
		count: int = 1,
		mode_of_payment: str | None = None,
		posting_date: str | None = None,
	):
		self.check_permission("write")
		for _index in range(count):
			# A draft contract charges its deposits on the first invoice; a submitted one has them paid apart
			if self.docstatus == DocStatus.draft():
				self.make_deposit(deposit_type, amount).insert()
				continue

			deposit = self.make_deposit(deposit_type, amount, posting_date or nowdate())
			deposit.docstatus = DocStatus.submitted()
			deposit.insert()
			if mode_of_payment:
				deposit.record_payment(mode_of_payment, posting_date)

	def on_webform_save(self, webform):
		from bookings.bookings.shopping_cart.settings import get_shopping_cart_settings

		if self.signature:
			self.signature_checkbox = 1

		if self.signature_checkbox:
			self.validate_contract()

		if sales_order := frappe.db.get_value(
			"Sales Order", dict(docstatus=1, booking_contract=self.amended_contract or self.name)
		):
			sales_order_doc: SalesOrder = frappe.get_doc("Sales Order", sales_order)  # type: ignore
			redirect_url = sales_order_doc.get_redirect_url(get_shopping_cart_settings(), payment_link=True)

			return {"redirect": redirect_url or "/bookings-ui/orders"}

	@frappe.whitelist()
	def send_to_customer(self):
		from frappe.core.doctype.communication.email import _make as make_communication
		from frappe.utils import get_url
		from frappe.utils.jinja import get_email_from_template

		if frappe.session.user == "Guest":
			frappe.throw(_("This user is not allowed to send this contract"))

		redirect_url = get_url(f"/bookings-ui/contract/{squoted(self.name or '')}")
		user, is_new = self.create_or_get_user(redirect_url)
		self.link_customer_and_user(user.name)

		if is_new:
			# The contract email below carries the set-password link: do not send the reset email too.
			link = user._reset_password(send_email=False)
		else:
			link = redirect_url

		email_args = {
			"doctype": self.doctype,
			"name": self.name,
			"recipients": self.email,
			"sender": frappe.session.user,
			"now": True,
			"attachments": [
				frappe.attach_print(
					self.doctype,
					self.name,
					file_name=self.name,
					print_format=self.print_format,
				)
			]
			if self.print_format
			else [],
			"args": dict(
				link=link,
				site_url=get_url(),
				first_name=user.first_name or user.last_name or _("user"),
				last_name=user.last_name,
				user=user.name,
				created_by=self.owner,
				user_is_new=is_new,
			),
			"communication_type": "Automated Message",
			"send_email": True,
		}

		if custom_template_name := frappe.db.get_single_value(
			"Booking Settings", "contract_notification_template"
		):
			email_template = frappe.get_doc("Email Template", custom_template_name)
			formatted_email = email_template.get_formatted_email({"doc": self.as_dict()})

			email_args.update(
				{
					"subject": formatted_email.get("subject"),
					"content": formatted_email.get("message"),
				}
			)

		else:
			message, text_content = get_email_from_template("booking_contract", email_args.get("args"))
			email_args.update(
				{
					"subject": _("Your contract is ready to be signed"),
					"content": message,
				}
			)

		frappe.enqueue(method=make_communication, queue="short", timeout=300, is_async=True, **email_args)

		self.db_set("status", "Pending Signature")

	@frappe.whitelist()
	def validate_contract(self):
		self.signature_checkbox = 1
		self.signatory = frappe.session.user
		self.signature_datetime = now_datetime()
		self.db_set("signature_checkbox", self.signature_checkbox)
		self.db_set("signatory", self.signatory)
		self.db_set("signature_datetime", self.signature_datetime)

		if self.amended_contract:
			self.terminate_previous_subscriptions()
			self.terminate_previous_amendments()
			self.set_amended_contract_status()
			self.cancel_superseded_credit_allocation_rules()
			self.create_sales_order()

		if not frappe.db.exists(
			"Sales Order", dict(docstatus=1, booking_contract=(self.amended_contract or self.name))
		):
			self.create_sales_order()

		self.db_set("status", "Active")
		self.set_status()

	def create_or_get_user(self, redirect_url: str | None = None):
		if not self.contact_person:
			frappe.throw(_("Please add a contact person to your contract first"))
		if contact_user := frappe.db.get_value("Contact", self.contact_person, "user"):
			return frappe.get_doc("User", contact_user), False

		else:
			contact: Contact = frappe.get_doc("Contact", self.contact_person)  # type: ignore

			if not contact.email_id:
				frappe.throw(_("Please set Email Address"))

			if contact.has_permission("write"):
				user: User = frappe.get_doc(
					{
						"doctype": "User",
						"first_name": contact.first_name,  # type: ignore
						"last_name": contact.last_name,
						"email": contact.email_id,
						"user_type": "Website User",
						"send_welcome_email": 0,
						"redirect_url": redirect_url,
					}
				).insert(ignore_permissions=True)

				return user, True

	def has_website_permission(self, ptype, user, verbose=False):
		customers, _ = get_customers_suppliers("Customer", frappe.session.user)
		if customers:
			return any(customer for customer in customers if customer == self.customer)

		return False

	@frappe.whitelist()
	def get_termination_date(self):
		if self.contract_end_date:
			return self.contract_end_date

		return self.get_minimum_termination_date()

	def get_minimum_termination_date(self):
		"""Return the inclusive end date, allowing notice during the minimum duration."""
		today = getdate(nowdate())
		return max(
			add_days(add_months(getdate(self.contract_start_date), self.minimum_duration), -1),
			add_months(today, self.prior_notice),
			today,
		)

	@frappe.whitelist()
	def terminate_contract(self, termination_date: str, prorate_last_invoice: bool = False):
		if not termination_date:
			return

		if self.termination_requested:
			return frappe.throw("This contract has already been terminated")

		if self.amended_contract:
			# The subscriptions of an amendment are linked to the original contract (#209):
			# terminating the original ends them and the whole lineage
			original_contract: BookingContract = frappe.get_doc("Booking Contract", self.amended_contract)  # type: ignore
			original_contract.terminate_contract(termination_date, prorate_last_invoice)
			self.reload()
			self.set_status()
			return

		initial_end_date = self.contract_end_date
		self.db_set(
			{
				"contract_end_date": termination_date,
				"initial_contract_end_date": initial_end_date,
				"termination_requested": True,
			}
		)

		for subscription in frappe.get_all(
			"Subscription", filters={"booking_contract": self.name}, fields=["name", "cancellation_date"]
		):
			# Non-fixed-duration subscriptions have no cancellation_date and must also be cancelled
			if not subscription.cancellation_date or getdate(subscription.cancellation_date) > getdate(
				termination_date
			):
				subscription_doc = frappe.get_doc("Subscription", subscription.name)
				subscription_doc.flags.booking_contract_termination = True
				subscription_doc.cancel_subscription(
					cancellation_date=termination_date,
					prorate_last_invoice=prorate_last_invoice,
					ignore_permissions=True,
				)

		self.set_status()
		self.terminate_amendments()

	@frappe.whitelist()
	def cancel_termination(self):
		self.check_permission("write")
		if not self.termination_requested or getdate(self.contract_end_date) < getdate(nowdate()):
			frappe.throw(_("This contract has no pending termination"))

		if self.amended_contract:
			# The termination is held by the original contract, with the subscriptions (#209)
			original_contract: BookingContract = frappe.get_doc("Booking Contract", self.amended_contract)  # type: ignore
			original_contract.cancel_termination()
			return

		# Each amendment ends the previous subscription and creates the next one, so only the newest
		# is still running: the others were ended by an amendment, not by the termination
		live_subscription = frappe.get_all(
			"Subscription",
			filters={"booking_contract": self.name},
			fields=["name", "cancellation_date"],
			order_by="creation desc",
			limit=1,
		)
		terminated_subscriptions = [
			s.name
			for s in live_subscription
			if s.cancellation_date and getdate(s.cancellation_date) == getdate(self.contract_end_date)
		]

		# The subscription refuses to resume a period already ordered up to the termination date:
		# the contract must then stay terminated too, whoever the caller is
		frappe.db.savepoint("cancel_termination")
		try:
			# Restored first: a fixed-duration subscription takes its cancellation date from the contract
			self.db_set({"contract_end_date": self.initial_contract_end_date, "termination_requested": False})
			for subscription in terminated_subscriptions:
				subscription_doc: Subscription = frappe.get_doc("Subscription", subscription)
				subscription_doc.flags.ignore_permissions = True
				subscription_doc.flags.booking_contract_termination = True
				subscription_doc.restart_subscription()
		except Exception:
			frappe.db.rollback(save_point="cancel_termination")
			raise

		self.terminate_amendments()

	def link_customer_and_user(self, user):
		if not frappe.db.exists("User", user):
			return

		# The contract signatory acts for the customer: explicit full rights.
		grant_owner_permission(user, self.customer)

	def terminate_previous_subscriptions(self):
		for subscription in frappe.get_all(
			"Subscription",
			filters={"booking_contract": self.amended_contract},
			fields=["name", "cancellation_date"],
		):
			# Non-fixed-duration subscriptions have no cancellation_date and must also be
			# cancelled — filtering on `cancellation_date > start` in the query would drop
			# them silently and leave the customer billed on both subscriptions (same guard
			# as terminate_contract, issue #100).
			if subscription.cancellation_date and getdate(subscription.cancellation_date) <= getdate(
				self.amendment_start_date
			):
				continue

			subscription_doc: Subscription = frappe.get_doc("Subscription", subscription.name)
			subscription_doc.flags.booking_contract_amendment = True
			# The amendment bills from its start date: the days of the period already ordered after
			# it are credited, or taken off the order if it is not invoiced yet (#212). The customer
			# may sign on the portal, without the rights to credit the invoice or update the order.
			with run_as_administrator():
				subscription_doc.cancel_subscription(
					cancellation_date=add_days(self.amendment_start_date, -1),
					prorate_last_invoice=True,
					ignore_permissions=True,
				)

	def set_amended_contract_status(self):
		frappe.db.set_value("Booking Contract", self.amended_contract, "status", "Amended")

	def terminate_amendments(self):
		# The amendments share the termination of the original contract, whichever contract requested it
		for amendment in frappe.get_all("Booking Contract", filters={"amended_contract": self.name}):
			frappe.db.set_value(
				"Booking Contract",
				amendment.name,
				{
					"contract_end_date": self.contract_end_date,
					"termination_requested": self.termination_requested,
				},
			)

	def terminate_previous_amendments(self):
		for amendment in frappe.get_all(
			"Booking Contract", filters={"amended_contract": self.amended_contract, "name": ("!=", self.name)}
		):
			frappe.db.set_value("Booking Contract", amendment.name, "status", "Terminated")

	def get_template_pricing(self):
		if not self.recurring_rate and self.contract_type:
			contract_pricing = get_contract_pricing(self)
			self.recurring_rate = contract_pricing.get("recurring_fee", 0.0)
			self.one_time_fees = contract_pricing.get("one_time_fee", 0.0)

	def create_credit_allocation_rules_from_type(self):
		if not self.contract_type:
			return

		credit_rules = frappe.get_all(
			"Booking Contract Type Credit Rule",
			filters={"parent": self.contract_type, "parenttype": "Booking Contract Type"},
			fields=["booking_credit_type", "recurrence", "quantity", "expiration_days"],
		)

		for rule in credit_rules:
			bcar = frappe.new_doc("Booking Credit Allocation Rule")
			bcar.customer = self.customer
			bcar.booking_contract = self.name
			bcar.start_date = self.contract_start_date
			bcar.booking_credit_type = rule.booking_credit_type
			bcar.recurrence = rule.recurrence
			bcar.quantity = rule.quantity
			bcar.expiration_days = rule.expiration_days
			bcar.flags.ignore_permissions = True
			bcar.insert()

	def submit_booking_credit_allocation_rules(self):
		for allocation_rule in frappe.get_all(
			"Booking Credit Allocation Rule",
			filters={"booking_contract": self.name, "docstatus": 0},
		):
			bcar = frappe.get_doc("Booking Credit Allocation Rule", allocation_rule.name)
			bcar.flags.ignore_permissions = True
			bcar.submit()

	def cancel_booking_credit_allocation_rules(self):
		self._cancel_credit_allocation_rules([self.name])

	def cancel_superseded_credit_allocation_rules(self):
		"""Cancel the credit rules of the contract(s) this amendment supersedes — the
		amended contract and any earlier amendment in its lineage. The amendment creates
		its own rules, so the previous ones must stop granting credits (already-granted
		credits are kept via ignore_linked_doctypes)."""
		lineage = frappe.get_all(
			"Booking Contract", filters={"amended_contract": self.amended_contract}, pluck="name"
		)
		superseded = [c for c in [*lineage, self.amended_contract] if c and c != self.name]
		if superseded:
			self._cancel_credit_allocation_rules(superseded)

	def _cancel_credit_allocation_rules(self, booking_contracts):
		for allocation_rule in frappe.get_all(
			"Booking Credit Allocation Rule",
			filters={"booking_contract": ["in", booking_contracts], "docstatus": 1},
		):
			bcar = frappe.get_doc("Booking Credit Allocation Rule", allocation_rule.name)
			bcar.flags.ignore_permissions = True
			bcar.ignore_linked_doctypes = ("Booking Credit",)
			bcar.cancel()


@contextmanager
def ignore_account_permission():
	"""Let a trusted server flow set accounts the session user may not read."""
	previous = frappe.flags.get("ignore_account_permission")
	frappe.flags.ignore_account_permission = True
	try:
		yield
	finally:
		frappe.flags.ignore_account_permission = previous


# Documents linked to the original contract only, whichever contract of the lineage they belong to
LINEAGE_LINKED_DOCTYPES = ("Subscription", "Sales Order", "Sales Invoice")


@frappe.whitelist()
def get_open_count(doctype: str, name: str, items: str | list[str] | None = None) -> dict:
	"""Connections counts of a contract. An amendment also lists the subscription and the
	documents of its lineage, which stay linked to the original contract (#189)."""
	from frappe.desk.notifications import get_open_count as get_linked_document_counts

	counts = get_linked_document_counts(doctype, name, items)
	found = counts.get("count")
	if not isinstance(found, dict):
		return counts

	contract: BookingContract = frappe.get_lazy_doc("Booking Contract", name)  # type: ignore
	if not contract.amended_contract:
		return counts

	lineage = contract.get_contract_lineage()
	external_links = []
	for link in found["external_links_found"]:
		if link["doctype"] not in LINEAGE_LINKED_DOCTYPES:
			external_links.append(link)
			continue

		names = frappe.get_list(
			link["doctype"],
			filters={"booking_contract": ("in", lineage)},
			pluck="name",
			order_by="creation desc",
		)
		# Sent as internal links, listed by name: the client would otherwise filter on this amendment
		found["internal_links_found"].append(
			{"doctype": link["doctype"], "names": names, "count": len(names), "open_count": 0}
		)

	found["external_links_found"] = external_links
	return counts


@frappe.whitelist()
def get_contract_pricing(doc):
	parsed_doc: "BookingContract" = frappe.parse_json(doc)  # type: ignore
	if parsed_doc.contract_type and parsed_doc.customer and parsed_doc.company:
		contract_type = frappe.get_doc("Booking Contract Type", parsed_doc.contract_type)
		return contract_type.run_method(
			"get_contract_pricing", company=parsed_doc.company, customer=parsed_doc.customer
		)

	return {"recurring_fee": 0.0, "one_time_fee": 0.0}


@frappe.whitelist()
def get_additional_item_rate(item_code: str, customer: str, company: str) -> float:
	"""Fetch the default price-list rate for an annex item on a Booking Contract."""
	from bookings.bookings.doctype.booking_contract_type.booking_contract_type import get_item_price

	if not (item_code and customer and company):
		return 0.0

	# Endpoint exposes per-customer pricing; gate on read access to both records.
	frappe.has_permission("Customer", "read", doc=customer, throw=True)
	frappe.has_permission("Item", "read", doc=item_code, throw=True)

	uom = frappe.db.get_value("Item", item_code, ["sales_uom", "stock_uom"], as_dict=True)
	if not uom:
		return 0.0

	return get_item_price(company, item_code, customer, uom.get("sales_uom") or uom.get("stock_uom"))


def get_customer_primary_contact(customer):
	con = frappe.qb.DocType("Contact")
	dlink = frappe.qb.DocType("Dynamic Link")

	return (
		frappe.qb.from_(con)
		.join(dlink)
		.on(con.name == dlink.parent)
		.select(con.name, con.email_id)
		.where(dlink.link_name == customer)
		.run(as_dict=True)
	)


def before_subscription_insert(doc, method):
	if doc.booking_contract:
		doc.no_automatic_payment = frappe.db.get_value(
			"Booking Contract", doc.booking_contract, "no_automatic_payment"
		)


def after_subscription_insert(doc, method):
	# Wire the contract's recurring credit rules to the subscription so
	# automatic_booking_credit_allocation (Subscription on_process) re-processes them
	# each billing period instead of only once on submit (#186). Amendment rules are
	# linked separately from create_sales_order — their subscription references the
	# original contract, not the amendment that owns the rules.
	if doc.booking_contract:
		link_credit_allocation_rules_to_subscription(doc.booking_contract, doc.name)


def link_credit_allocation_rules_to_subscription(booking_contract, subscription):
	rules = frappe.get_all(
		"Booking Credit Allocation Rule",
		filters={"booking_contract": booking_contract, "subscription": ["is", "not set"], "docstatus": 1},
		pluck="name",
	)
	for rule in rules:
		frappe.db.set_value("Booking Credit Allocation Rule", rule, "subscription", subscription)

	return rules


def on_subscription_validation(doc, method):
	validate_cancellation_set_by_contract(doc)

	if doc.flags.booking_contract_amendment:
		validate_subscription_cancellation(doc)
	elif follows_contract_end_date(doc):
		doc.cancellation_date = frappe.db.get_value(
			"Booking Contract", doc.booking_contract, "contract_end_date"
		)


def follows_contract_end_date(doc) -> bool:
	"""A fixed-term contract sets the end of its subscription when the subscription is created,
	terminated or resumed. Other saves keep the date in place (#214): an amendment ends the
	previous subscription before the contract end, and the subscription of a cancelled contract
	is stopped by hand."""
	if not (doc.is_new() or doc.flags.booking_contract_termination):
		return False

	return bool(frappe.db.get_value("Booking Contract", doc.booking_contract, "fixed_duration"))


def validate_cancellation_set_by_contract(doc):
	# A submitted contract and its subscription must end together: stopping or resuming the
	# subscription on its own bills a terminated contract, or ends a running one. Subscriptions
	# without a contract, or whose contract was cancelled, stay free to stop and resume.
	if doc.is_new() or doc.flags.booking_contract_amendment or doc.flags.booking_contract_termination:
		return

	if (
		not doc.booking_contract
		or frappe.db.get_value("Booking Contract", doc.booking_contract, "docstatus") != 1
	):
		return

	previous = doc.get_doc_before_save()
	previous_date = getdate(previous.cancellation_date) if previous and previous.cancellation_date else None
	new_date = getdate(doc.cancellation_date) if doc.cancellation_date else None
	if previous_date != new_date:
		frappe.throw(
			_(
				"Subscription {0} is billed under booking contract {1}. Terminate the contract, or cancel its termination, from the contract instead."
			).format(doc.name, doc.booking_contract)
		)


def validate_subscription_cancellation(doc):
	if not doc.cancellation_date:
		return

	if not doc.flags.booking_contract_amendment and (
		minimum_duration := frappe.db.get_value("Booking Contract", doc.booking_contract, "minimum_duration")
	):
		if month_diff(doc.cancellation_date, doc.start) < minimum_duration:
			frappe.throw(
				_("This subscription cannot be cancelled before the {0}").format(
					format_date(add_months(doc.start, minimum_duration))
				)
			)


def get_list_context(context=None):
	context.update(
		{
			"title": _("Your contracts"),
			"no_cache": 1,
			"no_breadcrumbs": True,
			"show_sidebar": frappe.session.user != "Guest",
			"get_list": get_contracts_list,
		}
	)


def get_contracts_list(doctype, txt, filters, limit_start, limit_page_length=20, order_by="starts_on"):
	query_filters = {"status": ("in", ["Pending Signature", "Active", "Terminated", "Amended"])}

	customers, _ = get_customers_suppliers("Customer", frappe.session.user)
	if customers:
		query_filters.update({"customer": ("in", customers)})

	else:
		query_filters.update({"email": frappe.session.user})

	meta = frappe.get_meta("Booking Contract")
	colors = {state.title: state.color for state in meta.states}
	contracts = frappe.get_all(
		"Booking Contract",
		filters=query_filters,
		fields=[
			"name",
			"route",
			"status",
			"contract_start_date",
			"contract_end_date",
			"customer",
			"contract_type",
			"amended_contract",
			"amendment_start_date",
		],
	)

	for contract in contracts:
		contract["indicator_color"] = colors.get(contract.status).lower()

	return contracts


def update_contracts_status():
	for contract in frappe.get_all(
		"Booking Contract",
		filters=[
			["status", "not in", ["Terminated", "Cancelled"]],
			["contract_end_date", "<", nowdate()],
			["contract_end_date", "is", "set"],
		],
	):
		frappe.db.set_value("Booking Contract", contract.name, "status", "Terminated")
		for amemdment in frappe.get_all(
			"Booking Contract", filters={"amended_contract": contract.name, "docstatus": 1}
		):
			frappe.db.set_value("Booking Contract", amemdment.name, "status", "Terminated")
