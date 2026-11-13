# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

from contextlib import contextmanager
from functools import cached_property
from typing import TYPE_CHECKING

import frappe
from erpnext.accounts.doctype.payment_request.payment_request import get_mode_of_payment_for_company
from erpnext.utilities import webshop_app_import_guard
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, is_desk

if TYPE_CHECKING:
	from bookings.bookings.utils.pricing import RegistrationPrice


@contextmanager
def run_as_administrator():
	"""Book what a payment gateway callback confirmed, whatever user the callback runs as."""
	previous_session = frappe._dict(frappe.session)
	previous_form_dict = frappe.local.form_dict
	# nosemgrep: frappe-semgrep-rules.rules.security.frappe-setuser -- gateway callback books the payment, restored in finally
	frappe.set_user("Administrator")
	try:
		yield
	finally:
		# nosemgrep: frappe-semgrep-rules.rules.security.frappe-setuser -- gateway callback books the payment, restored in finally
		frappe.set_user(previous_session.user)
		frappe.local.session.update(previous_session)
		frappe.local.form_dict = previous_form_dict


def _get_shopping_cart_settings():
	with webshop_app_import_guard():
		from webshop.webshop.shopping_cart.cart import get_shopping_cart_settings

	return get_shopping_cart_settings()


class DuplicateRegistration(frappe.ValidationError):
	"""Raised when a duplicate registration is found for the same user (or email address if user is missing)."""

	@classmethod
	def throw(cls, registration: "EventRegistration | None" = None):
		if is_desk():
			return cls.throw_desk(registration)
		return cls.throw_website(registration)

	@classmethod
	def throw_desk(cls, registration: "EventRegistration | None" = None):
		frappe.throw(_("User is already registered for this event."), cls)

	@classmethod
	def throw_website(cls, registration: "EventRegistration | None" = None):
		if not (registration and registration.event):
			return cls.throw_desk()
		event_route = frappe.get_cached_value("Event", registration.event, "route")
		msg = _(
			"You have already registered for this event. You can cancel your registration on the event page: {0}"
		)
		link = f'<a href="/{event_route}">{event_route}</a>'
		msg = msg.format(link)
		frappe.throw(msg, cls)


class DuplicateRegistrationEmail(DuplicateRegistration):
	"""Raised when a duplicate registration is found for the same email address."""

	@classmethod
	def throw_website(cls, registration):
		frappe.throw(_("A registration with the same email address already exists."), cls)


class RegistrationNotAllowed(frappe.ValidationError):
	"""Raised when a website visitor registers to an event that is not open to their registration."""

	@classmethod
	def throw(cls):
		frappe.throw(_("This event is not open to registrations."), cls)


class PaymentAmountMismatch(frappe.ValidationError):
	"""Raised when a payment Web Form would charge another amount than the one invoiced."""

	@classmethod
	def throw(cls, charged, expected):
		frappe.throw(
			_(
				"The amount to pay ({0}) is not the amount of the registration ({1}). Please contact the organizer."
			).format(charged, expected),
			cls,
		)


class CannotDeletePaidRegistration(frappe.ValidationError):
	@classmethod
	def throw(cls, registration: "EventRegistration"):
		frappe.throw(_("Cannot delete paid registration: {0}").format(registration.name), cls)


class EventRegistration(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		amended_from: DF.Link | None
		amount: DF.Currency
		attended: DF.Check
		company: DF.Link | None
		contact: DF.Link | None
		customer: DF.Link | None
		email: DF.Data
		event: DF.Link
		first_name: DF.Data
		last_name: DF.Data
		mobile_number: DF.Data | None
		payment_gateway: DF.Link | None
		payment_status: DF.Literal[
			"", "Unpaid", "Pending", "Paid", "Refunded", "To refund", "Failed", "Cancelled"
		]
		qty: DF.Int
		reference_no: DF.Data | None
		user: DF.Link | None
	# end: auto-generated types

	@cached_property
	def event_doc(self):
		return frappe.get_doc("Event", self.event)

	def validate(self):
		if cint(self.qty) < 1:
			self.qty = 1

		if self.is_new() and not self.is_registered_by_staff():
			self.validate_event_accepts_website_registrations()
			self.reset_server_fields()

		self.amount = self.get_payment_amount()
		self.validate_duplicates()
		self.validate_available_capacity_of_event()
		self.validate_registration_cutoff()

		self.create_or_link_with_contact()
		if not self.contact and self.get_payment_amount() > 0:
			frappe.throw("A contact is required to register for paid events")

	def on_submit(self):
		self.add_contact_to_event()

	def on_cancel(self):
		# Prevent cancellation propagation to linked Sales Invoice.
		self.ignore_linked_doctypes = ["Sales Invoice"]
		self.remove_contact_from_event()

	def on_trash(self):
		if self.amount and self.payment_status == "Paid" and self.docstatus != 2:
			CannotDeletePaidRegistration.throw(self)

	def is_registered_by_staff(self) -> bool:
		"""Desk users who may manage registrations can register anybody to any event."""
		user = frappe.session.user
		if user == "Guest" or frappe.get_cached_value("User", user, "user_type") != "System User":
			return False
		return frappe.has_permission("Event Registration", "create", user=user)

	def validate_event_accepts_website_registrations(self):
		"""Apply to every website path (web form, portal) the rules of `register_to_event`."""
		event = self.event_doc
		if not event.get("published") or not event.get("allow_registrations"):
			RegistrationNotAllowed.throw()
		if frappe.session.user == "Guest" and event.get("disable_guest_registration"):
			RegistrationNotAllowed.throw()

	def reset_server_fields(self):
		"""A web form can list any field: never trust the values that the server sets itself."""
		self.user = frappe.session.user if frappe.session.user != "Guest" else None
		self.customer = None
		self.payment_status = ""
		self.reference_no = None
		self.attended = 0
		self.amount = flt(frappe.db.get_value("Event", self.event, "registration_amount"))
		if self.meta.has_field("item_code"):
			self.item_code = None

	def validate_duplicates(self):
		if self.allow_multiple_registrations_for_same_user():
			# Allow one User to register multiple times (for example, for different members of a same family).
			# Allow desk System Users to register some people multiple times.
			return

		base_filters = {"event": self.event, "name": ("!=", self.name), "docstatus": 1}
		if frappe.db.exists(
			"Event Registration",
			{"email": self.email, **base_filters},
		):
			DuplicateRegistrationEmail.throw(self)

		if (
			self.user
			and self.user != "Guest"
			and frappe.db.exists(
				"Event Registration",
				{"user": self.user, **base_filters},
			)
		):
			DuplicateRegistration.throw(self)

	def allow_multiple_registrations_for_same_user(self):
		# Use get_value because field might not exist.
		if not self.event_doc.allow_registrations:
			return False
		if not self.event_doc.get("allow_multiple_registrations", False):
			return False
		return True

	def validate_available_capacity_of_event(self):
		if self.docstatus == 1:
			remaining_capacity = self.get_event_remaining_capacity()
			if remaining_capacity <= 0:
				from bookings.bookings.doctype.event_registration.event.event import EventIsFull

				EventIsFull.throw()

	def validate_registration_cutoff(self):
		if self.docstatus != 1 or is_desk():
			return

		from bookings.bookings.doctype.event_registration.event.event import (
			RegistrationClosed,
			get_registration_cutoff,
			is_registration_closed,
		)

		cutoff = get_registration_cutoff(self.event_doc)
		if is_registration_closed(self.event_doc.starts_on, cutoff):
			RegistrationClosed.throw(cutoff)

	def get_event_remaining_capacity(self):
		event_info = frappe.db.get_value(
			"Event", self.event, ["allow_registrations", "max_number_of_registrations"], as_dict=True
		)
		max_number_of_registrations = int(event_info["max_number_of_registrations"] or 0)

		if not event_info["allow_registrations"]:  # no limit
			return float("inf")
		if not max_number_of_registrations:  # no limit
			return float("inf")

		from pypika import functions as fn

		ER = frappe.qb.DocType("Event Registration")
		return max_number_of_registrations - int(
			frappe.qb.select(fn.Count(ER.star))
			.from_(ER)
			.where((ER.name != self.name) & (ER.event == self.event) & (ER.docstatus == 1))
			.run()[0][0]
		)

	def set_company_from_cart_settings(self):
		if self.meta.has_field("company"):
			self.company = _get_shopping_cart_settings().company

	def create_or_link_with_contact(self):
		contact = self.contact
		if not contact and self.email:
			contact = frappe.db.get_value("Contact", dict(email_id=self.email))

		if not contact and self.user:
			contact = frappe.db.get_value("Contact", dict(user=self.user))

		if not contact and self.email:
			contact_doc = frappe.get_doc(
				{
					"doctype": "Contact",
					"first_name": self.first_name,
					"last_name": self.last_name,
					"user": self.user,
				}
			)
			contact_doc.add_email(self.email, is_primary=1)
			contact_doc.insert(ignore_permissions=True)
			contact = contact_doc.name

		self.contact = contact

	def add_contact_to_event(self):
		if not self.contact:
			return
		event = frappe.get_doc("Event", self.event)
		event.add_participant(self.contact)
		event.save(ignore_permissions=True)

	def remove_contact_from_event(self):
		if not self.contact:
			return
		event = frappe.get_doc("Event", self.event)
		event.remove_participant(self.contact)
		event.save(ignore_permissions=True)

	def on_payment_authorized(self, status: str, reference_no: str | None = None):
		try:
			# Draft, Initiated, Pending, Paid, Failed, Cancelled, Completed
			new_status = status
			curr_status = self.payment_status or "Unpaid"  # Probably created from the desk

			if self.get_payment_amount() <= 0:
				self.db_set("payment_status", new_status)
				frappe.log_error(
					message=f"A payment for {self!r} was received with status {new_status!r} (ref_no: {reference_no}) but the payment amount is zero (or negative)",
				)
				return

			PAID_STATUSES = ("Authorized", "Completed", "Paid")
			if new_status in PAID_STATUSES and curr_status in ("Unpaid", "Pending"):
				self.flags.ignore_permissions = True
				self.db_set(
					"payment_status", "Paid", commit=True
				)  # Commit because we this is a change we don't want to lose
				self.db_set("reference_no", reference_no, commit=True)
				self.submit()

				if not self.payment_gateway:
					frappe.throw(_("Missing Payment Gateway"))
				if not reference_no:
					frappe.throw(_("Missing Reference Number"))

				self.make_paid_invoice(reference_no)
				if not frappe.in_test:
					frappe.db.commit()
			elif new_status in ("Failed", "Cancelled"):
				self.set("payment_status", new_status)
				self.flags.ignore_permissions = True
				self.cancel()
			elif new_status == "Pending" and curr_status == "Unpaid":
				self.set("payment_status", new_status)
				self.flags.ignore_permissions = True
				self.save()
		except Exception:
			self.log_error(title=_("Event Registration Payment Error"))

	def make_paid_invoice(self, reference_no: str):
		# The payment gateway confirms the payment as Guest, who may read no account nor
		# payment entry: book it as the payment requests of the gateway callbacks do (#215)
		with run_as_administrator():
			invoice = self.make_and_submit_invoice()
			self.make_payment_entry(
				reference_no=reference_no, payment_gateway=self.payment_gateway, invoice_doc=invoice
			)

	def on_webform_save(self, webform):
		# The document is created from the Web Form, it means that someone wants to register
		self.user = self.user or (frappe.session.user if frappe.session.user != "Guest" else None)
		if not self.company:
			self.set_company_from_cart_settings()

		self.payment_status = "Unpaid"
		if self.flags.in_payment_webform:
			self.validate_webform_payment_amount(webform)
		else:
			# Free registration
			self.payment_status = ""
			self.submit()  # Automatically submit when created from a Web Form.

	def validate_webform_payment_amount(self, webform):
		"""The gateway charges the amount of the web form: it must be the amount that is invoiced."""
		get_amount = getattr(webform, "get_amount", None)
		if not get_amount:
			return
		charged = flt(get_amount(self))
		expected = flt(cint(self.qty) * self.get_payment_amount())
		if abs(charged - expected) >= 0.01:
			PaymentAmountMismatch.throw(charged, expected)

	def get_payment_amount(self) -> float:
		"""This is a PURE function that returns the per-unit amount to be paid (INCLUDING taxes)
		for the Event Registration.
		This function should not depend on the value of the `amount` field unless it returns it unchanged.

		In other words, the following code should guarantee `amt1 == amt2`:
		```python
		amt1 = self.amount = self.get_payment_amount()
		amt2 = self.amount = self.get_payment_amount()
		```

		The price is derived from the Item's selling price-list rate (see `get_item_code`), so the
		amount charged matches the amount displayed on the portal. When no Item is configured (free
		or legacy flat-amount events) it falls back to the `amount` field, which is fetched from
		`Event.registration_amount` (or 0 for free events).
		"""
		return self._registration_price().rate

	def get_item_code(self, throw: bool = True):
		"""Returns the item_code of the Item used for the invoicing.
		The Item is fetched, in order, from the Event Registration, Event, Booking Settings.
		Returns None (or throws when `throw` is True) when no Item is configured.
		"""
		from bookings.bookings.utils.pricing import get_registration_item_code

		if item_code := self.get("item_code", None):
			return str(item_code)
		elif item_code := get_registration_item_code(
			frappe.get_cached_value("Event", self.event, "registration_item_code")
		):
			return item_code
		if throw:
			frappe.throw(_("Item code not specified for Event Registration"))
		return None

	def _registration_price(self, company: str | None = None) -> "RegistrationPrice":
		"""The flat amount is read on each call: `amount` may change, the Item price may not."""
		from bookings.bookings.utils.pricing import RegistrationPrice

		return RegistrationPrice(
			self.get_item_code(throw=False), self._item_price_details, flt(self.amount), company
		)

	@cached_property
	def _item_price_details(self):
		"""Item price-list rate + currency for this registration's Item, or None when no Item is set.

		Memoized per document. Must NOT call `get_invoicing_details` (that would recurse through
		`get_payment_amount`). Uses `_find_existing_customer` (never creating a Customer) so that
		pricing stays side-effect-free during `validate`.
		"""
		from bookings.bookings.utils.pricing import get_item_price_details

		item_code = self.get_item_code(throw=False)
		if not item_code:
			return None
		return get_item_price_details(
			item_code,
			customer=self._find_existing_customer(),
			company=self._get_company(),
		)

	def _get_company(self):
		company = None
		if self.meta.has_field("company"):
			# Get company from Registration, useful for multi-company mode
			company = self.get("company", None)
		if not company:
			# Else, get it from Webshop Settings as a last resort
			company = _get_shopping_cart_settings().company
		return company

	def _find_existing_customer(self) -> str | None:
		"""Returns the Customer linked to the Contact, without creating one."""
		if not self.contact:
			return None

		contact_name = self.contact
		D = frappe.qb.DocType("Dynamic Link")
		res = (
			frappe.qb.from_(D)
			.select(D.link_name)
			.where((D.parenttype == "Contact") & (D.parent == contact_name) & (D.parentfield == "links"))
			.where(D.link_doctype == "Customer")
			.limit(1)
		).run()
		if res:
			return res[0][0]

		C = frappe.qb.DocType("Customer")
		res = (frappe.qb.from_(C).select(C.name).where(C.customer_name == contact_name).limit(1)).run()
		if res:
			return res[0][0]

		return None

	def get_or_make_customer(self) -> str:
		"""Returns the Customer associated with the Contact, creating it if needed."""
		if customer := self._find_existing_customer():
			return customer

		customer = self._make_and_link_to_new_customer()
		return customer.name

	def _make_and_link_to_new_customer(self):
		from erpnext.selling.doctype.customer.customer import make_customer_from_contact

		contact = frappe.get_doc("Contact", self.contact)
		contact.flags.ignore_permissions = True
		customer = make_customer_from_contact(contact, ignore_permissions=True)
		customer.update(
			{
				"customer_type": "Individual",
			}
		)
		customer.save()

		contact.append(
			"links",
			{
				"link_doctype": customer.doctype,
				"link_name": customer.name,
			},
		)
		contact.save()
		return customer

	from functools import cache

	@cache  # noqa
	def get_invoicing_details(self):
		company = self._get_company()

		# `rate` is per-unit (see get_payment_amount). When the price comes from an Item, invoice in
		# the price-list currency so the charge matches the portal display; otherwise fall back to the
		# company's default currency.
		price = self._registration_price(company)
		rate = price.rate
		currency = price.currency

		return frappe._dict(
			company=company,
			currency=currency,
			rate=rate,
			customer=self.get_or_make_customer(),
			item_code=self.get_item_code(),
			qty=self.qty,
			amount=self.qty * rate,
		)

	def _set_fields_in_invoice(self, si: Document):
		details = self.get_invoicing_details()
		if details.amount <= 0:
			frappe.throw(_("Registration amount is zero but an invoice was requested."))
		si.update(
			{
				"doctype": "Sales Invoice",
				"company": details.company,
				"currency": details.currency,
				"customer": details.customer,
			}
		)
		si.append(
			"items",
			{
				"item_code": details.item_code,
				"qty": details.qty,
				"rate": details.rate,
				"event_registration": self.name,
			},
		)
		si.run_method("set_missing_values")
		si.run_method("calculate_taxes_and_totals")
		return si

	def make_and_submit_invoice(self):
		si = frappe.new_doc("Sales Invoice")
		si.flags.ignore_permissions = True
		self._set_fields_in_invoice(si)

		si.insert()
		si.submit()
		self.add_comment_about_document(si)

		return si

	def make_payment_entry(self, *, reference_no, payment_gateway, invoice_doc, mode_of_payment=None):
		# Imports
		from erpnext.accounts.doctype.payment_request.payment_request import (
			_get_payment_gateway_controller,
		)
		from erpnext.accounts.doctype.sales_invoice.sales_invoice import get_bank_cash_account
		from frappe.utils import nowdate

		# Check parameters
		if isinstance(payment_gateway, str):
			payment_gateway = frappe.get_doc("Payment Gateway", payment_gateway)

		if not payment_gateway:
			frappe.throw(_("Missing Payment Gateway"))

		# Invoicing and Payment data
		details = self.get_invoicing_details()
		base_amount = details.amount
		fee_amount = 0.0
		# exchange_rate = 1.0  # TODO

		mode_of_payment = mode_of_payment or get_mode_of_payment_for_company(
			details.company, payment_gateway.name
		)

		# Update fee information if needed
		controller = _get_payment_gateway_controller(payment_gateway.name)
		if hasattr(controller, "get_transaction_fees"):
			fee_information = controller.get_transaction_fees(reference_no)
			base_amount = fee_information.base_amount
			fee_amount = fee_information.fee_amount
			# exchange_rate = fee_information.exchange_rate

		# Get destination account
		paid_to = get_bank_cash_account(mode_of_payment=mode_of_payment, company=details.company)
		if paid_to and "account" in paid_to:
			paid_to = paid_to["account"]

		pe = frappe.get_doc(
			{
				"doctype": "Payment Entry",
				"payment_type": "Receive",
				"party_type": "Customer",
				"party": details.customer,
				"company": details.company,
				# TODO: Handle exchange rates and currencies
				"paid_from_account_currency": details.currency,
				"paid_to_account_currency": details.currency,
				"source_exchange_rate": 1,
				"target_exchange_rate": 1,
				"reference_no": reference_no,
				"reference_date": nowdate(),
				"received_amount": base_amount - fee_amount,
				"paid_amount": base_amount - fee_amount,
				"mode_of_payment": mode_of_payment,
				"paid_to": paid_to,
			}
		)
		pe.append(
			"references",
			{
				"reference_doctype": invoice_doc.doctype,
				"reference_name": invoice_doc.name,
				"allocated_amount": base_amount,
			},
		)

		if fee_amount > 0.0:
			write_off_account, default_cost_center = frappe.get_cached_value(
				"Company", details.company, ["write_off_account", "cost_center"]
			)
			mop_details = frappe.db.get_value(
				"Mode of Payment Account",
				dict(parent=mode_of_payment, company=details.company),
				["fee_account", "cost_center"],
				as_dict=True,
			)
			fee_account = mop_details.fee_account or write_off_account
			fee_cost_center = mop_details.cost_center or default_cost_center
			if fee_account and fee_cost_center:
				pe.append(
					"deductions",
					{
						"account": fee_account,
						"cost_center": fee_cost_center,
						"amount": fee_amount,
					},
				)

		pe.flags.ignore_permissions = True
		pe.insert()
		pe.submit()
		self.add_comment_about_document(pe)

		if fee_amount > 0.0 and not (mop_details.fee_account and mop_details.cost_center):
			# Add warning about fees not going into the right account/cost center.
			pe.add_comment(
				"Comment",
				_(
					"Mode of Payment '{0}' must have a Fee Account and Cost Center for the fees ({1}) to be correctly assigned."
				).format(mode_of_payment, fee_amount),
				comment_email="Administrator",
			)

		return pe

	def add_comment_about_document(self, other_doc: Document):
		msg = _("{0}: {1}").format(_(other_doc.doctype), other_doc.name)
		html = f'<a href="{other_doc.get_url()}">{msg}</a>'
		self.add_comment("Comment", html, comment_email="Administrator")

	def get_linked_invoices(self):
		SII = frappe.qb.DocType("Sales Invoice Item")
		query = (
			frappe.qb.from_(SII)
			# Select the name(s) of the Sales Invoice(s)
			.select(SII.parent)
			.distinct()
			# Use the row's creation time as a proxy for the invoice's creation time
			.orderby(SII.creation)
			# Is linked to this Event Registration
			.where(SII.event_registration == self.name)
			# Is an item of a Sales Invoice (superfluous check?)
			.where(SII.parenttype == "Sales Invoice")
		)
		res = [{"doctype": "Sales Invoice", "name": str(r[0])} for r in query.run()]
		return res


@frappe.whitelist()
def get_linked_invoices(name: str):
	doc: EventRegistration = frappe.get_doc("Event Registration", name)
	return doc.get_linked_invoices()


@frappe.whitelist()
def submit_then_make_invoice(source_name: str, target_doc=None):
	"""
	Create an unsaved Sales Invoice, set the Registration's payment_status to Paid and submit it.
	"""
	from frappe.model.mapper import get_mapped_doc

	def postprocess(registration: EventRegistration, invoice: Document):
		registration._set_fields_in_invoice(invoice)
		registration.set("payment_status", "Paid")
		registration.submit()

	return get_mapped_doc(
		"Event Registration",
		source_name,
		{
			"Event Registration": {
				"doctype": "Sales Invoice",
			}
		},
		postprocess=postprocess,
	)


@frappe.whitelist()
def mark_as_refunded(name: str):
	doc: EventRegistration = frappe.get_doc("Event Registration", name)
	if doc.docstatus == 2 and doc.payment_status == "Paid":
		doc.db_set("payment_status", "Refunded")


def _ensure_event_started(event: str):
	"""Reject attendance marking for events that have not yet started."""
	from frappe.utils import get_datetime, now_datetime

	starts_on = frappe.db.get_value("Event", event, "starts_on")
	if starts_on and get_datetime(starts_on) > now_datetime():
		frappe.throw(
			_("Cannot mark attendance: this event has not started yet."),
			title=_("Event has not started"),
		)


@frappe.whitelist()
def mark_attended(name: str) -> dict:
	"""Mark a submitted Event Registration as attended and grant the linked badge.

	Returns a small dict reporting the granted badge (if any), so the form can show feedback.
	The badge grant is invoked explicitly here rather than relying on the ``on_update`` hook —
	this guarantees the side-effect happens regardless of the save path.
	"""
	from bookings.bookings.doctype.booking_badge.booking_badge import grant_badge_from_event_attendance

	doc: EventRegistration = frappe.get_doc("Event Registration", name)
	doc.check_permission("write")

	if doc.docstatus != 1:
		frappe.throw(_("Only submitted registrations can be marked attended."))
	if doc.attended:
		return {"already_attended": True, "granted_badge": None}

	_ensure_event_started(doc.event)

	doc.db_set("attended", 1)
	doc.reload()
	granted = grant_badge_from_event_attendance(doc)
	return {"already_attended": False, "granted_badge": granted}


@frappe.whitelist()
def get_attendance_roster(event: str) -> list[dict]:
	"""Return submitted registrations not yet marked attended, for bulk-mark dialog."""
	if not frappe.has_permission("Event Registration", ptype="write"):
		raise frappe.PermissionError
	return frappe.get_all(
		"Event Registration",
		filters={"event": event, "docstatus": 1, "attended": 0},
		fields=["name", "first_name", "last_name", "email", "user"],
		order_by="last_name asc, first_name asc",
	)


@frappe.whitelist()
def bulk_mark_attended(event: str, names) -> dict:
	"""Mark a subset of an event's submitted registrations as attended and grant the badge.

	Scoped to a single event by design: the bulk dialog is opened from one Event form
	and lists that event's roster. We validate the event once instead of per row.
	"""
	from bookings.bookings.doctype.booking_badge.booking_badge import _grant_badge

	if isinstance(names, str):
		names = frappe.parse_json(names)
	if not isinstance(names, list) or not names:
		frappe.throw(_("Invalid registration list"))

	if not frappe.has_permission("Event Registration", ptype="write"):
		raise frappe.PermissionError

	_ensure_event_started(event)

	badge_type = frappe.db.get_value("Event", event, "grants_badge_type")

	rows = frappe.get_all(
		"Event Registration",
		filters={"name": ("in", names), "event": event},
		fields=["name", "docstatus", "attended", "user"],
	)

	marked = 0
	skipped = 0
	granted = 0
	for row in rows:
		if row.docstatus != 1 or row.attended:
			skipped += 1
			continue

		frappe.db.set_value("Event Registration", row.name, "attended", 1, update_modified=False)
		marked += 1

		# Default validity is applied by ``BookingBadge.before_insert``.
		if badge_type and row.user and _grant_badge(row.user, badge_type):
			granted += 1

	return {"marked": marked, "skipped": skipped, "granted": granted}


@frappe.whitelist()
def get_user_info(event: str = ""):
	user = frappe.session.user

	if user == "Guest":
		return {}

	values: dict = frappe.db.get_value(
		"User", user, ["first_name", "last_name", "email", "mobile_no"], as_dict=True
	)  # type: ignore

	if event:
		values["allow_multiple_registrations"] = frappe.db.get_value(
			"Event",
			{
				"name": event,
				"allow_registrations": True,
			},
			"allow_multiple_registrations",
		)
		values["qty"] = 1

	return values


@frappe.whitelist(allow_guest=True)
def register_to_event(event, data):
	event = frappe.get_doc("Event", event)
	if not event.published:
		raise frappe.exceptions.PermissionError()
	if not event.allow_registrations:
		raise frappe.exceptions.PermissionError()
	if event.registration_form:  # Uses a custom Web Form, possibly paid
		frappe.throw("The simplified registration form is disabled for this event.")

	data = frappe.parse_json(data)

	user = frappe.session.user if frappe.session.user != "Guest" else None

	if frappe.session.user == "Guest":
		if getattr(event, "disable_guest_registration", False):
			raise frappe.exceptions.PermissionError()

	try:
		doc = frappe.get_doc(
			{
				**data,
				"doctype": "Event Registration",
				"event": event.name,
				"user": user,
			}
		)

		doc.flags.ignore_permissions = True
		doc.submit()
		return doc
	except DuplicateRegistration:
		raise
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Event registration error")
		frappe.clear_messages()
		raise


@frappe.whitelist()
def cancel_registration(event):
	user = frappe.session.user

	event = frappe.get_doc("Event", event)
	if not event.published:
		raise frappe.exceptions.PermissionError()
	if not event.allow_cancellations:
		raise frappe.exceptions.ValidationError()

	docname = frappe.db.get_value("Event Registration", dict(user=user, event=event.name, docstatus=1))
	if docname:
		doc = frappe.get_doc("Event Registration", docname)
		doc.flags.ignore_permissions = True
		doc.cancel()

	return docname


@frappe.whitelist()
def cancel_registration_by_name(name):
	user = frappe.session.user

	doc = frappe.get_doc("Event Registration", name)
	if doc.user != user:
		raise frappe.exceptions.PermissionError()

	event = frappe.get_doc("Event", doc.event)
	if not event.published:
		raise frappe.exceptions.PermissionError()
	if not event.allow_cancellations:
		raise frappe.exceptions.ValidationError()

	doc.flags.ignore_permissions = True

	if doc.docstatus == 0:
		doc.delete()
	elif doc.docstatus == 1:
		doc.cancel()
	elif doc.docstatus == 2:
		return
