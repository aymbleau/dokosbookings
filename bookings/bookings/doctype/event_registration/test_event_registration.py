# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import os
import shutil
from unittest.mock import patch

import frappe
from frappe.model.docstatus import DocStatus
from frappe.utils import add_days, add_to_date, get_site_path, now_datetime, nowdate

from bookings.bookings.doctype.event_registration.event.event import (
	PaidRegistrationFormNotSupported,
	get_event_registration_price,
	get_registrant_emails,
)
from bookings.bookings.doctype.event_registration.event_registration import (
	DuplicateRegistrationEmail,
	PaymentAmountMismatch,
	RegistrationNotAllowed,
	cancel_registration,
	register_to_event,
)
from bookings.bookings.utils.pricing import RegistrationPrice, get_item_price_details
from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.event_registration import register_to_event as register_on_portal

TEST_COMPANY = "Mappemonde"
TEST_PRICE_LIST = "Test Event Price List"


class TestEventRegistration(BookingsTestSuite):
	"""
	Integration tests for EventRegistration.
	Use this class for testing interactions between multiple components.
	"""

	def tearDown(self):
		super().tearDown()

	def _create_test_event(self, **kwargs):
		defaults = {
			"doctype": "Event",
			"subject": f"Test Event {frappe.generate_hash(length=6)}",
			"starts_on": f"{add_days(nowdate(), 7)} 10:00:00",
			"event_type": "Public",
			"published": 1,
			"allow_registrations": 1,
			"allow_cancellations": 1,
			"max_number_of_registrations": 0,
		}
		defaults.update(kwargs)
		event = frappe.get_doc(defaults)
		event.insert(ignore_permissions=True)
		return event

	def _ensure_price_list(self):
		if not frappe.db.exists("Price List", TEST_PRICE_LIST):
			frappe.get_doc(
				{
					"doctype": "Price List",
					"price_list_name": TEST_PRICE_LIST,
					"selling": 1,
					"currency": "EUR",
				}
			).insert(ignore_permissions=True)
		# Make the cart resolve to this price list / company during pricing.
		frappe.db.set_single_value("Booking Settings", "cart_price_list", TEST_PRICE_LIST)
		frappe.db.set_single_value("Booking Settings", "cart_company", TEST_COMPANY)
		# On this branch pricing resolves the cart price list / company from Webshop Settings
		# (via get_shopping_cart_settings), not Booking Settings, so configure that singleton too.
		frappe.db.set_single_value("Webshop Settings", "price_list", TEST_PRICE_LIST)
		frappe.db.set_single_value("Webshop Settings", "company", TEST_COMPANY)
		frappe.clear_document_cache("Webshop Settings")
		# Auto-created customers (get_or_make_customer) inherit the global defaults, which point
		# at group-type records in a fresh test site and fail Customer validation.
		frappe.db.set_default("customer_group", "Individual")
		frappe.db.set_default("territory", "France")
		return TEST_PRICE_LIST

	def _ensure_item_group(self):
		item_group = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
		if item_group:
			return item_group
		root = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ""}, "name")
		item_group = "Test Event Items"
		frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": item_group,
				"parent_item_group": root or "All Item Groups",
				"is_group": 0,
			}
		).insert(ignore_permissions=True)
		return item_group

	def _create_item_with_price(self, rate, price_list=None):
		"""Create a sales Item with an Item Price of `rate` in `price_list`. Returns the item_code."""
		price_list = price_list or self._ensure_price_list()
		item_code = self._create_item()
		frappe.get_doc(
			{
				"doctype": "Item Price",
				"item_code": item_code,
				"price_list": price_list,
				"selling": 1,
				"price_list_rate": rate,
			}
		).insert(ignore_permissions=True)
		return item_code

	def _create_item(self):
		"""Create a sales Item without price. Returns the item_code."""
		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"EVT-ITEM-{frappe.generate_hash(length=6)}",
				"item_group": self._ensure_item_group(),
				"stock_uom": "Unit",
				"is_stock_item": 0,
				"is_sales_item": 1,
			}
		).insert(ignore_permissions=True)
		return item.name

	def _make_registration(self, event, qty=1, email=None):
		reg = frappe.get_doc(
			{
				"doctype": "Event Registration",
				"event": event.name,
				# Pin to the EUR test company so it matches the EUR price list currency
				# (the global default company in tests is a USD "_Test Company").
				"company": TEST_COMPANY,
				"first_name": "Test",
				"last_name": "User",
				"email": email or f"reg-{frappe.generate_hash(length=6)}@test.example",
				"qty": qty,
			}
		)
		reg.flags.ignore_permissions = True
		reg.insert(ignore_permissions=True)
		return reg

	def test_item_priced_event_charges_item_price(self):
		self._ensure_price_list()
		item_code = self._create_item_with_price(50)
		event = self._create_test_event(registration_item_code=item_code)

		reg = self._make_registration(event)

		self.assertEqual(reg.get_payment_amount(), 50)
		self.assertEqual(reg.amount, 50)

		details = reg.get_invoicing_details()
		self.assertEqual(details.item_code, item_code)
		self.assertEqual(details.rate, 50)
		self.assertEqual(details.amount, 50)

	def _make_payment_gateway(self):
		gateway = frappe.get_doc(
			{"doctype": "Payment Gateway", "gateway": f"_Test Event Gateway {frappe.generate_hash(length=6)}"}
		).insert(ignore_permissions=True)
		bank_account = frappe.db.get_value(
			"Account", {"company": TEST_COMPANY, "account_type": ("in", ("Bank", "Cash")), "is_group": 0}
		)
		frappe.get_doc(
			{
				"doctype": "Mode of Payment",
				"mode_of_payment": gateway.name,
				"type": "Bank",
				"enabled": 1,
				"accounts": [
					{
						"company": TEST_COMPANY,
						"default_account": bank_account,
						"payment_gateway": gateway.name,
					}
				],
			}
		).insert(ignore_permissions=True)
		return gateway.name

	def test_gateway_payment_confirmed_as_guest_invoices_the_registration(self):
		"""Issue #215: the gateway webhook confirms the payment as Guest, who may read no
		account. The registration must still get its invoice and payment entry."""
		self._ensure_price_list()
		event = self._create_test_event(registration_item_code=self._create_item_with_price(50))
		registration = self._make_registration(event)
		registration.db_set({"payment_status": "Unpaid", "payment_gateway": self._make_payment_gateway()})

		frappe.set_user("Guest")
		try:
			with (
				patch(
					"erpnext.accounts.doctype.payment_request.payment_request._get_payment_gateway_controller",
					return_value=object(),
				),
				# The test site's default selling price list is in INR: no rate fetched online
				patch("erpnext.controllers.accounts_controller.get_exchange_rate", return_value=1),
			):
				frappe.get_doc("Event Registration", registration.name).on_payment_authorized(
					"Completed", "_test-gateway-ref"
				)
		finally:
			frappe.set_user("Administrator")

		registration.reload()
		self.assertEqual(registration.payment_status, "Paid")
		invoices = registration.get_linked_invoices()
		self.assertEqual(len(invoices), 1)
		invoice = frappe.get_doc("Sales Invoice", invoices[0]["name"])
		self.assertEqual(invoice.docstatus, 1)
		self.assertEqual(invoice.grand_total, 50)
		self.assertTrue(
			frappe.db.exists(
				"Payment Entry Reference",
				{"reference_name": invoice.name, "docstatus": 1, "allocated_amount": 50},
			)
		)

	def test_free_event_still_free(self):
		event = self._create_test_event()
		reg = self._make_registration(event)
		self.assertEqual(reg.get_payment_amount(), 0)

	def test_legacy_flat_amount_fallback(self):
		# No item on the event: the price falls back to `registration_amount`.
		# `registration_amount` is only kept when a registration Web Form is set
		# (see DokosEvent.clear_amount_if_no_webform).
		event = self._create_test_event(registration_form="event-registration-form", registration_amount=30)
		reg = self._make_registration(event)
		self.assertEqual(reg.amount, 30)
		self.assertEqual(reg.get_payment_amount(), 30)

	def test_item_price_overrides_registration_amount(self):
		# When both are set, the Item price wins over the flat registration_amount.
		self._ensure_price_list()
		item_code = self._create_item_with_price(75)
		event = self._create_test_event(registration_item_code=item_code, registration_amount=30)

		reg = self._make_registration(event)
		self.assertEqual(reg.get_payment_amount(), 75)

	def test_registration_price_reads_item_price(self):
		# Paid events bill an Item: registration_amount is reset to 0, the price comes from the Item.
		self._ensure_price_list()
		item_code = self._create_item_with_price(60)
		event = self._create_test_event(registration_item_code=item_code)
		self.assertEqual(event.registration_amount, 0)

		price = event.get_registration_price()
		self.assertEqual(price.item_code, item_code)
		self.assertEqual(price.rate, 60)
		self.assertEqual(price.currency, "EUR")
		self.assertFalse(price.is_free)

	def test_registration_price_falls_back_to_flat_amount(self):
		self._ensure_price_list()
		event = self._create_test_event(registration_form="event-registration-form", registration_amount=30)
		self.assertEqual(event.get_registration_price().rate, 30)

		# An Item without price falls back to the flat amount too.
		unpriced_event = self._create_test_event(
			registration_form="event-registration-form",
			registration_amount=25,
			registration_item_code=self._create_item(),
		)
		self.assertEqual(unpriced_event.get_registration_price().rate, 25)

	def test_registration_price_of_free_event(self):
		self._ensure_price_list()
		price = self._create_test_event().get_registration_price()
		self.assertIsNone(price.item_code)
		self.assertEqual(price.rate, 0)
		self.assertTrue(price.is_free)

	def test_registration_price_uses_company_currency_without_item(self):
		price = RegistrationPrice(flat_amount=10, company=TEST_COMPANY)
		self.assertEqual(price.rate, 10)
		self.assertEqual(price.currency, frappe.get_cached_value("Company", TEST_COMPANY, "default_currency"))

	def test_event_card_price_equals_charge(self):
		self._ensure_price_list()
		item_code = self._create_item_with_price(42)
		event = self._create_test_event(registration_item_code=item_code)
		reg = self._make_registration(event, qty=2)

		displayed = get_event_registration_price(event.name)
		self.assertEqual(displayed.rate, 42)
		self.assertEqual(displayed.rate, reg.get_payment_amount())
		self.assertEqual(displayed.currency, reg.get_invoicing_details().currency)

	def test_display_equals_charge(self):
		self._ensure_price_list()
		item_code = self._create_item_with_price(42)
		event = self._create_test_event(registration_item_code=item_code)
		reg = self._make_registration(event)

		displayed = get_item_price_details(item_code, company=TEST_COMPANY)
		self.assertIsNotNone(displayed)
		self.assertEqual(displayed.rate, reg.get_payment_amount())

	def test_qty_handling_is_per_unit(self):
		self._ensure_price_list()
		item_code = self._create_item_with_price(50)
		event = self._create_test_event(registration_item_code=item_code)
		reg = self._make_registration(event, qty=3)

		# get_payment_amount is per-unit; the total is qty * rate.
		self.assertEqual(reg.get_payment_amount(), 50)
		details = reg.get_invoicing_details()
		self.assertEqual(details.rate, 50)
		self.assertEqual(details.amount, 150)

	def test_get_payment_amount_is_idempotent(self):
		self._ensure_price_list()
		item_code = self._create_item_with_price(50)
		event = self._create_test_event(registration_item_code=item_code)
		reg = self._make_registration(event)

		amt1 = reg.amount = reg.get_payment_amount()
		amt2 = reg.amount = reg.get_payment_amount()
		self.assertEqual(amt1, amt2)

		# Fallback path must be idempotent too.
		free_event = self._create_test_event(
			registration_form="event-registration-form", registration_amount=20
		)
		free_reg = self._make_registration(free_event)
		amt1 = free_reg.amount = free_reg.get_payment_amount()
		amt2 = free_reg.amount = free_reg.get_payment_amount()
		self.assertEqual(amt1, amt2)
		self.assertEqual(amt2, 20)

	def test_validate_image_is_public(self):
		file_content = b"test content"
		file_name = f"test_private_image_{frappe.generate_hash(length=8)}.png"
		private_file_doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": file_name,
				"content": file_content,
				"is_private": True,
			}
		)
		private_file_doc.insert()
		private_url = private_file_doc.file_url

		self.assertTrue(private_file_doc.is_private)
		self.assertTrue(private_url.startswith("/private/"))

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "Test Event for Image Validation",
				"starts_on": "2026-02-04 12:00:00",
				"event_type": "Public",
				"image": private_file_doc.file_url,
			}
		)
		event.insert()

		self.assertFalse(event.image.startswith("/private/"))

		file_doc = frappe.get_doc("File", private_file_doc.name)
		file_doc.is_private = True
		file_doc.save()

		source_path = get_site_path(private_file_doc.file_url.strip("/"))
		destination_path = get_site_path("public", "files", private_file_doc.file_name)

		if os.path.exists(source_path):
			shutil.copyfile(source_path, destination_path)

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "Test Event for Image Validation",
				"starts_on": "2026-02-04 12:00:00",
				"event_type": "Public",
				"image": private_file_doc.file_url,
			}
		)

		with self.assertRaises(FileExistsError):
			event.insert()

	def test_register_to_event_creates_registration(self):
		event = self._create_test_event()

		reg = register_to_event(
			event.name,
			frappe.as_json(
				{"first_name": "Alice", "last_name": "Martin", "email": "alice.martin@test.example"}
			),
		)

		self.assertIsNotNone(reg)
		self.assertEqual(reg.docstatus, 1)
		self.assertEqual(reg.event, event.name)

	def test_duplicate_registration_blocked(self):
		event = self._create_test_event()

		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Bob", "last_name": "Durand", "email": "bob.durand@test.example"}),
		)

		with self.assertRaises(DuplicateRegistrationEmail):
			register_to_event(
				event.name,
				frappe.as_json(
					{"first_name": "Bob", "last_name": "Durand", "email": "bob.durand@test.example"}
				),
			)

	def test_event_capacity_enforced(self):
		from bookings.bookings.doctype.event_registration.event.event import EventIsFull

		event = self._create_test_event(
			max_number_of_registrations=1,
			allow_multiple_registrations=1,
		)

		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Eve", "last_name": "Petit", "email": "eve.petit@test.example"}),
		)

		with self.assertRaises(EventIsFull):
			register_to_event(
				event.name,
				frappe.as_json(
					{"first_name": "Frank", "last_name": "Grand", "email": "frank.grand@test.example"}
				),
			)

	def test_registration_blocked_within_default_cutoff(self):
		from bookings.bookings.doctype.event_registration.event.event import RegistrationClosed

		event = self._create_test_event(starts_on=add_to_date(now_datetime(), hours=1, as_string=True))

		with self.assertRaises(RegistrationClosed):
			register_to_event(
				event.name,
				frappe.as_json({"first_name": "Gina", "last_name": "Roy", "email": "gina.roy@test.example"}),
			)

	def test_registration_allowed_outside_default_cutoff(self):
		event = self._create_test_event()  # starts 7 days out by default

		reg = register_to_event(
			event.name,
			frappe.as_json({"first_name": "Hugo", "last_name": "Simon", "email": "hugo.simon@test.example"}),
		)

		self.assertEqual(reg.docstatus, 1)

	def test_registration_cutoff_disabled_when_zero(self):
		with BookingsTestSuite.change_settings("Booking Settings", {"registration_cutoff": 0}):
			event = self._create_test_event(starts_on=add_to_date(now_datetime(), hours=1, as_string=True))

			reg = register_to_event(
				event.name,
				frappe.as_json(
					{"first_name": "Ivy", "last_name": "Blanc", "email": "ivy.blanc@test.example"}
				),
			)

			self.assertEqual(reg.docstatus, 1)

	def test_registration_cutoff_event_override_loosens_default(self):
		# The global default (24h) would normally block an event starting in 2h; a shorter
		# Event-level override should allow the registration through.
		event = self._create_test_event(
			starts_on=add_to_date(now_datetime(), hours=2, as_string=True),
			registration_cutoff=3600,
		)

		reg = register_to_event(
			event.name,
			frappe.as_json({"first_name": "Jack", "last_name": "Petit", "email": "jack.petit@test.example"}),
		)

		self.assertEqual(reg.docstatus, 1)

	def test_registration_cutoff_event_override_tightens_default(self):
		from bookings.bookings.doctype.event_registration.event.event import RegistrationClosed

		with BookingsTestSuite.change_settings("Booking Settings", {"registration_cutoff": 0}):
			event = self._create_test_event(
				starts_on=add_to_date(now_datetime(), hours=1, as_string=True),
				registration_cutoff=7200,
			)

			with self.assertRaises(RegistrationClosed):
				register_to_event(
					event.name,
					frappe.as_json(
						{"first_name": "Kim", "last_name": "Roux", "email": "kim.roux@test.example"}
					),
				)

	def test_desk_registration_bypasses_cutoff(self):
		from unittest.mock import patch

		event = self._create_test_event(starts_on=add_to_date(now_datetime(), hours=1, as_string=True))

		with patch(
			"bookings.bookings.doctype.event_registration.event_registration.is_desk", return_value=True
		):
			reg = register_to_event(
				event.name,
				frappe.as_json(
					{"first_name": "Leo", "last_name": "Faure", "email": "leo.faure@test.example"}
				),
			)

		self.assertEqual(reg.docstatus, 1)

	def test_cancel_registration_cancels_document(self):
		event = self._create_test_event()

		frappe.set_user("Administrator")
		reg = register_to_event(
			event.name,
			frappe.as_json({"first_name": "Admin", "last_name": "User", "email": "admin@example.com"}),
		)
		self.assertEqual(reg.docstatus, 1)

		cancel_registration(event.name)

		reg.reload()
		self.assertEqual(reg.docstatus, 2)

	def test_cancellation_blocked_when_not_allowed(self):
		event = self._create_test_event(allow_cancellations=0)

		frappe.set_user("Administrator")
		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Admin", "last_name": "User", "email": "admin@example.com"}),
		)

		with self.assertRaises(frappe.exceptions.ValidationError):
			cancel_registration(event.name)

	def test_get_registrant_emails_returns_confirmed_emails(self):
		event = self._create_test_event(allow_multiple_registrations=1)

		register_to_event(
			event.name,
			frappe.as_json(
				{"first_name": "Alice", "last_name": "Martin", "email": "alice.martin@test.example"}
			),
		)
		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Bob", "last_name": "Durand", "email": "bob.durand@test.example"}),
		)

		emails = get_registrant_emails(event.name)
		self.assertIn("alice.martin@test.example", emails)
		self.assertIn("bob.durand@test.example", emails)
		self.assertEqual(len(emails), 2)

	def test_get_registrant_emails_excludes_cancelled(self):
		event = self._create_test_event()

		frappe.set_user("Administrator")
		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Admin", "last_name": "User", "email": "admin@test.example"}),
		)
		cancel_registration(event.name)

		emails = get_registrant_emails(event.name)
		self.assertEqual(emails, [])

	def test_get_registrant_emails_deduplicates(self):
		event = self._create_test_event(allow_multiple_registrations=1)

		register_to_event(
			event.name,
			frappe.as_json(
				{"first_name": "Alice", "last_name": "Martin", "email": "alice.martin@test.example"}
			),
		)
		register_to_event(
			event.name,
			frappe.as_json(
				{"first_name": "Alice", "last_name": "Martin 2", "email": "alice.martin@test.example"}
			),
		)

		emails = get_registrant_emails(event.name)
		self.assertEqual(len(emails), 1)
		self.assertEqual(emails[0], "alice.martin@test.example")

	def test_get_registrant_emails_empty_event(self):
		event = self._create_test_event()
		emails = get_registrant_emails(event.name)
		self.assertEqual(emails, [])

	def _paid_registration_forms(self, *web_forms):
		return patch(
			"bookings.bookings.doctype.event_registration.event.event.is_paid_registration_form",
			side_effect=lambda web_form: web_form in web_forms,
		)

	def test_new_event_refuses_paid_registration_form(self):
		with self._paid_registration_forms("event-registration-form"):
			with self.assertRaises(PaidRegistrationFormNotSupported):
				self._create_test_event(registration_form="event-registration-form")

	def test_existing_event_with_paid_registration_form_can_still_be_saved(self):
		event = self._create_test_event(registration_form="event-registration-form", registration_amount=30)
		with self._paid_registration_forms("event-registration-form"):
			event.subject = f"{event.subject} (updated)"
			event.save(ignore_permissions=True)
		self.assertEqual(event.registration_form, "event-registration-form")
		self.assertEqual(event.registration_amount, 30)

	def test_existing_event_cannot_switch_to_paid_registration_form(self):
		event = self._create_test_event()
		with self._paid_registration_forms("event-registration-form"):
			event.registration_form = "event-registration-form"
			with self.assertRaises(PaidRegistrationFormNotSupported):
				event.save(ignore_permissions=True)

	def _new_website_registration(self, event, session_user="Guest", **values):
		"""Insert a registration as a website visitor, as the web form does."""
		reg = frappe.get_doc(
			{
				"doctype": "Event Registration",
				"event": event.name,
				"company": TEST_COMPANY,
				"first_name": "Web",
				"last_name": "Visitor",
				"email": f"web-{frappe.generate_hash(length=6)}@test.example",
				**values,
			}
		)
		frappe.set_user(session_user)
		try:
			reg.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		return reg

	def _make_website_user(self):
		return (
			frappe.get_doc(
				{
					"doctype": "User",
					"email": f"web-user-{frappe.generate_hash(length=6)}@test.example",
					"first_name": "Web",
					"user_type": "Website User",
					"send_welcome_email": 0,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def test_guest_cannot_register_to_unpublished_event(self):
		event = self._create_test_event(published=0)
		with self.assertRaises(RegistrationNotAllowed):
			self._new_website_registration(event)

	def test_website_user_cannot_register_when_registrations_are_closed(self):
		event = self._create_test_event(allow_registrations=0)
		with self.assertRaises(RegistrationNotAllowed):
			self._new_website_registration(event, session_user=self._make_website_user())

	def test_desk_user_can_register_to_unpublished_event(self):
		event = self._create_test_event(published=0)
		reg = self._make_registration(event)
		self.assertTrue(reg.name)

	def test_guest_registers_on_portal_through_registration_form(self):
		frappe.db.set_value("Web Form", "event-registration-form", "published", 1)
		event = self._create_test_event(registration_form="event-registration-form")
		email = f"jane-{frappe.generate_hash(length=6)}@test.example"

		frappe.set_user("Guest")
		try:
			register_on_portal(event=event.name, first_name="Jane", last_name="Doe", email=email)
		finally:
			frappe.set_user("Administrator")

		self.assertEqual(
			frappe.db.get_value("Event Registration", {"event": event.name, "email": email}, "docstatus"),
			DocStatus.submitted(),
		)

	def test_website_values_for_server_fields_are_ignored(self):
		event = self._create_test_event(registration_form="event-registration-form", registration_amount=30)
		customer = frappe.db.get_value("Customer", {}, "name")
		reg = self._new_website_registration(
			event, amount=1, customer=customer, payment_status="Paid", user="Administrator", attended=1
		)
		self.assertEqual(reg.amount, 30)
		self.assertFalse(reg.customer)
		self.assertFalse(reg.user)
		self.assertFalse(reg.payment_status)
		self.assertFalse(reg.attended)

	def test_payment_webform_must_charge_the_invoiced_amount(self):
		event = self._create_test_event(registration_form="event-registration-form", registration_amount=30)
		reg = self._make_registration(event, qty=2)
		reg.flags.in_payment_webform = True

		class _WebForm:
			def __init__(self, amount):
				self.amount = amount

			def get_amount(self, doc):
				return self.amount

		with self.assertRaises(PaymentAmountMismatch):
			reg.on_webform_save(_WebForm(30))

		reg.on_webform_save(_WebForm(60))
		self.assertEqual(reg.payment_status, "Unpaid")

	def test_portal_registration_through_bespoke_web_form(self):
		from bookings.ui.api_handlers import event_registration as portal

		web_form = frappe.get_doc(
			{
				"doctype": "Web Form",
				"title": f"Bespoke Registration {frappe.generate_hash(length=6)}",
				"doc_type": "Event Registration",
				"module": "Bookings",
				"published": 1,
				"web_form_fields": [
					{"fieldname": "first_name", "fieldtype": "Data", "label": "First Name", "reqd": 1},
					{"fieldname": "last_name", "fieldtype": "Data", "label": "Last Name", "reqd": 1},
					{"fieldname": "column_break_1", "fieldtype": "Column Break"},
					{"fieldname": "email", "fieldtype": "Data", "label": "Email Address", "reqd": 1},
				],
			}
		).insert(ignore_permissions=True)
		event = self._create_test_event(registration_form=web_form.name)

		form = portal.get_event_registration_form(event.name)
		self.assertNotIn("Column Break", [df["fieldtype"] for df in form["form"]["fields"]])

		portal.register_to_event(
			event=event.name, first_name="John", last_name="Doe", email="john.doe@test.example"
		)
		self.assertTrue(
			frappe.db.exists(
				"Event Registration", {"event": event.name, "email": "john.doe@test.example", "docstatus": 1}
			)
		)
		web_form.reload().save(ignore_permissions=True)
