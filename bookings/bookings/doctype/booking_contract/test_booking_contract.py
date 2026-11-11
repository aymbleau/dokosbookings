# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import Mock, patch

import erpnext
import frappe
from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
from erpnext.accounts.doctype.subscription.subscription_state_manager import SubscriptionPeriod
from erpnext.accounts.doctype.subscription.test_subscription import create_subscription
from erpnext.selling.doctype.quotation.mapper import _make_sales_order
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from frappe.database.schema import add_column
from frappe.desk.form.load import run_onload
from frappe.tests.utils import make_test_objects
from frappe.utils import add_days, add_months, date_diff, getdate, nowdate

from bookings.bookings.api.widgets import get_contract_occupancy_data
from bookings.bookings.doctype.booking_contract.booking_contract import (
	get_open_count,
	update_contracts_status,
)
from bookings.bookings.doctype.booking_credit.booking_credit import (
	automatic_booking_credit_allocation,
)
from bookings.bookings.doctype.booking_deposit.test_booking_deposit import (
	make_deposit_type,
	setup_deposit_accounting,
)
from bookings.bookings.web_form.booking_contract.booking_contract import terminate_contract
from bookings.patches import migrate_booking_deposits_to_types
from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.contract import get_minimum_termination_date, sign_contract
from bookings.ui.api_handlers.list import _postprocess_add_contract_billing

test_dependencies = ["Item", "Customer"]

LEGACY_DEPOSIT_COLUMNS = (
	("Booking Contract Type", "deposit", "Currency"),
	("Booking Contract", "deposit", "Currency"),
	("Sales Order", "booking_deposit", "Data"),
)


class TestBookingContract(BookingsTestSuite):
	def test_sign_contract_accepts_pending_status(self):
		contract = Mock()
		contract.has_webform_permission.return_value = True
		contract.status = "Pending"
		contract.amended_contract = None
		contract.name = "BOOK-CONTRACT-2026-00001"

		with (
			patch("bookings.ui.api_handlers.contract.frappe.get_doc", return_value=contract),
			patch("bookings.ui.api_handlers.contract.frappe.db.get_value", return_value=None),
		):
			sign_contract(contract.name)

		contract.validate_contract.assert_called_once_with()

	def test_sign_contract_rejects_non_pending_status(self):
		contract = Mock()
		contract.has_webform_permission.return_value = True
		contract.status = "Active"

		with patch("bookings.ui.api_handlers.contract.frappe.get_doc", return_value=contract):
			with self.assertRaises(frappe.ValidationError):
				sign_contract("BOOK-CONTRACT-2026-00001")

		contract.validate_contract.assert_not_called()

	def test_sign_contract_rejects_other_user_with_message(self):
		contract = Mock()
		contract.has_webform_permission.return_value = False

		with patch("bookings.ui.api_handlers.contract.frappe.get_doc", return_value=contract):
			with self.assertRaises(frappe.PermissionError) as ctx:
				sign_contract("BOOK-CONTRACT-2026-00001")

		self.assertEqual(str(ctx.exception), "You are not permitted to sign this contract")
		contract.validate_contract.assert_not_called()

	def test_sign_contract_hides_unexpected_errors_behind_plain_message(self):
		contract = Mock()
		contract.has_webform_permission.return_value = True
		contract.status = "Pending"
		contract.name = "BOOK-CONTRACT-2026-00001"
		contract.validate_contract.side_effect = RuntimeError("missing price list")

		with (
			patch("bookings.ui.api_handlers.contract.frappe.get_doc", return_value=contract),
			patch("bookings.ui.api_handlers.contract.frappe.db.rollback") as rollback,
			patch("bookings.ui.api_handlers.contract.frappe.db.commit"),
			patch("bookings.ui.api_handlers.contract.frappe.log_error") as log_error,
		):
			with self.assertRaises(frappe.ValidationError) as ctx:
				sign_contract(contract.name)

		self.assertEqual(
			str(ctx.exception), "The contract could not be signed. Please try again or contact us."
		)
		rollback.assert_called_once_with()
		log_error.assert_called_once()
		self.assertEqual(log_error.call_args.kwargs["reference_name"], contract.name)

	def test_has_webform_permission_ignores_email_case(self):
		contract = frappe.new_doc("Booking Contract")
		contract.email = "Signer@Example.com"

		with patch.object(frappe.local, "session", frappe._dict(user="signer@example.com")):
			self.assertTrue(contract.has_webform_permission())

		with patch.object(frappe.local, "session", frappe._dict(user="other@example.com")):
			self.assertFalse(contract.has_webform_permission())

	def test_has_webform_permission_falls_back_to_contact_email(self):
		contract = frappe.new_doc("Booking Contract")
		contract.email = None
		contract.contact_person = "_Test Contact"

		with (
			patch.object(frappe.local, "session", frappe._dict(user="signer@example.com")),
			patch(
				"bookings.bookings.doctype.booking_contract.booking_contract.frappe.db.get_value",
				return_value="signer@example.com",
			),
		):
			self.assertTrue(contract.has_webform_permission())

	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		# The migration patch reads columns that only sites older than the deposits table still have.
		# Added here, before any test data: a schema change commits the transaction.
		for doctype, column, fieldtype in LEGACY_DEPOSIT_COLUMNS:
			add_column(doctype, column, fieldtype)
			frappe.client_cache.delete_value(f"table_columns::tab{doctype}")

	def setUp(cls) -> None:
		make_test_objects("Item", ITEM_RECORDS)
		make_test_objects("Address", ADDRESS_RECORDS)
		make_test_objects("Contact", CONTACT_RECORDS)

		frappe.get_doc(
			{
				"doctype": "Recurrence Period",
				"title": "Monthly EOP",
				"billing_interval": "Month",
				"periodicity": "Month",
				"billing_interval_count": 1,
				"generate_invoice_at_period_start": 0,
			}
		).insert(ignore_if_duplicate=True)

		frappe.get_doc(
			{
				"doctype": "Recurrence Period",
				"title": "Monthly Generate 10 Days Before",
				"billing_interval": "Month",
				"periodicity": "Month",
				"billing_interval_count": 1,
				"generate_invoice_at_period_start": 1,
				"order_generation_days_before_period": 10,
			}
		).insert(ignore_if_duplicate=True)

		contract_type = frappe.get_doc(
			{
				"doctype": "Booking Contract Type",
				"contract_type": "Monthly Office Booking",
				"contract_template": "Lorem Ipsum {{ doc.name }}",
				"fixed_duration": 1,
				"contract_duration": 12,
				"minimum_duration": 6,
				"prior_notice": 1,
				"recurring_billing_item": "_Test Booking Item",
				"billing_recurrence": "Monthly",
			}
		)

		contract_type.insert(ignore_if_duplicate=True)
		# Every new contract drafts its type's deposits: start each test without any
		frappe.db.delete("Booking Contract Deposit", {"parent": "Monthly Office Booking"})

		super().setUp()

	def _create_booking_sales_order(self, rate=None, delivery_date=None, taxes=()):
		"""Create and submit a sales order with a recurring booking item."""
		sales_order = make_sales_order(do_not_save=True)
		for tax in taxes:
			sales_order.append("taxes", tax)
		sales_order.recurrence_period = "Monthly"
		sales_order.delivery_date = delivery_date or add_days(nowdate(), 10)
		if delivery_date:
			sales_order.transaction_date = delivery_date
		sales_order.append(
			"items",
			{
				"item_code": "_Test Booking Item",
				"qty": 1,
				"uom": "Unit",
				"description": "Test Item",
				"rate": rate,
			},
		)
		sales_order.insert()
		sales_order.submit()
		sales_order.reload()
		return sales_order

	def _create_contract_directly(self, **kwargs):
		"""Create a Booking Contract directly (without sales order chain)."""
		defaults = {
			"doctype": "Booking Contract",
			"customer": "_Test Customer",
			"customer_address": "_Test Billing Address Title-Billing",
			"company": erpnext.get_default_company(),
			"contract_type": "Monthly Office Booking",
			"contract_start_date": add_months(nowdate(), -12),
			"fixed_duration": 1,
			"minimum_duration": 6,
			"prior_notice": 1,
			"email": "jean@dupond.com",
		}
		defaults.update(kwargs)
		contract = frappe.get_doc(defaults)
		contract.insert(ignore_permissions=True)
		return contract

	def _amend_open_ended_contract(self):
		"""Open-ended contract amended in 30 days: returns (contract, original subscription, amendment start)."""
		frappe.get_doc(
			{
				"doctype": "Booking Contract Type",
				"contract_type": "Non-Fixed Amendable Booking",
				"contract_template": "Lorem Ipsum {{ doc.name }}",
				"amendment_template": "Avenant {{ doc.name }}",
				"fixed_duration": 0,
				"minimum_duration": 0,
				"prior_notice": 1,
				"recurring_billing_item": "_Test Booking Item",
				"billing_recurrence": "Monthly",
			}
		).insert(ignore_if_duplicate=True)

		contract = self._create_contract_directly(
			contract_type="Non-Fixed Amendable Booking",
			fixed_duration=0,
			minimum_duration=0,
			contract_start_date=add_months(nowdate(), -2),
			recurring_rate=100,
		)
		contract.submit()
		contract.validate_contract()

		original_so = frappe.db.get_value("Sales Order", {"booking_contract": contract.name})
		original_subscription = frappe.get_doc(
			"Subscription", frappe.db.get_value("Sales Order", original_so, "subscription")
		)
		# Precondition: open-ended subscription has no cancellation_date
		self.assertIsNone(original_subscription.cancellation_date)

		# Build the amendment the way the desk "Amend" button does (copy_doc with
		# amended_contract set), changing the additional items. before_insert resets the
		# signature/status/contract fields, so only the amendment fields need setting here.
		amendment_start = add_days(nowdate(), 30)
		amendment = frappe.copy_doc(contract)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = amendment_start
		amendment.additional_items = []
		amendment.append("additional_items", {"item_code": "_Test Annex Parking", "qty": 1, "rate": 50})
		amendment.insert(ignore_permissions=True)
		amendment.submit()
		amendment.validate_contract()

		return contract, original_subscription, amendment_start

	def _get_connection_counts(self, contract_name, items):
		found = get_open_count("Booking Contract", contract_name, items)["count"]
		return {
			link["doctype"]: link for link in found["external_links_found"] + found["internal_links_found"]
		}

	def test_amendment_lists_lineage_subscription_and_documents(self):
		"""Issue #189: the subscription and documents of an amendment stay linked to the original
		contract, so the amendment lists them through the lineage, on the desk and the portal."""
		contract, _original_subscription, _amendment_start = self._amend_open_ended_contract()
		amendment = frappe.get_doc("Booking Contract", {"amended_contract": contract.name})

		self.assertEqual(amendment.get_contract_lineage(), [contract.name, amendment.name])
		self.assertEqual(contract.get_contract_lineage(), [contract.name, amendment.name])

		items = ["Subscription", "Sales Order", "Sales Invoice", "Booking Deposit"]
		original_counts = self._get_connection_counts(contract.name, items)
		amendment_counts = self._get_connection_counts(amendment.name, items)

		for doctype in ("Subscription", "Sales Order"):
			linked = frappe.get_all(doctype, filters={"booking_contract": contract.name}, pluck="name")
			# The links are not moved: everything stays on the original contract
			self.assertEqual(len(linked), 2, doctype)
			self.assertEqual(original_counts[doctype]["count"], 2, doctype)
			self.assertEqual(amendment_counts[doctype]["count"], 2, doctype)
			self.assertCountEqual(amendment_counts[doctype]["names"], linked, doctype)

		# Deposits are linked to each contract and keep the standard count
		self.assertNotIn("names", amendment_counts["Booking Deposit"])

		contract.reload()
		self.assertEqual(contract.status, "Amended")
		run_onload(contract)
		self.assertEqual(contract.get_onload().current_amendment, amendment.name)

		# The subscription total comes from a simulated invoice, which gives 0 when the site
		# cannot build one. Set a known total to test only the lineage lookup.
		frappe.db.set_value("Subscription", {"booking_contract": contract.name}, "grand_total", 150)
		docs = [{"name": contract.name}, {"name": amendment.name}]
		_postprocess_add_contract_billing("Booking Contract", docs)
		self.assertEqual(docs[1].get("grand_total"), 150)
		self.assertEqual(docs[0].get("grand_total"), 150)

	def test_contract_creation_from_sales_order(self):
		sales_order = self._create_booking_sales_order()

		self.assertTrue(sales_order.subscription)
		self.assertTrue(sales_order.booking_contract)

		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		self.assertEqual(subscription.start, contract.contract_start_date)
		self.assertEqual(subscription.start, sales_order.from_date)
		self.assertEqual(subscription.cancellation_date, add_days(add_months(subscription.start, 12), -1))

	def test_contract_termination(self):
		sales_order = self._create_booking_sales_order()

		self.assertTrue(sales_order.subscription)
		self.assertTrue(sales_order.booking_contract)

		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		self.assertEqual(
			getdate(subscription.cancellation_date), getdate(add_days(add_months(subscription.start, 12), -1))
		)

		contract.terminate_contract(add_days(nowdate(), 15))

		subscription.reload()
		self.assertEqual(getdate(subscription.cancellation_date), getdate(add_days(nowdate(), 15)))
		self.assertFalse(subscription.prorate_last_invoice)

	def test_prorated_contract_termination(self):
		"""The period cut short by the termination is billed only for the days it covers."""
		sales_order = self._create_booking_sales_order(rate=300)
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		period = SubscriptionPeriod(subscription)
		last_period_start = add_days(period.get_next_period_end(subscription.start), 1)
		last_period_days = date_diff(period.get_next_period_end(last_period_start), last_period_start) + 1
		termination_date = str(add_days(last_period_start, 14))

		contract.terminate_contract(termination_date, prorate_last_invoice=True)

		for billing_date in (subscription.start, last_period_start):
			with patch.dict(frappe.flags, current_date=billing_date):
				subscription.reload()
				subscription.process()

		last_order = frappe.get_all(
			"Sales Order",
			filters={"subscription": subscription.name, "from_date": last_period_start},
			fields=["to_date", "net_total"],
		)
		self.assertEqual(len(last_order), 1)
		self.assertEqual(getdate(last_order[0].to_date), getdate(termination_date))
		self.assertAlmostEqual(last_order[0].net_total, 300 * 15 / last_period_days, delta=0.01)

	def test_non_fixed_duration_contract_termination(self):
		"""
		Issue #100: Terminating a non-fixed-duration contract should cancel
		linked subscriptions even when subscription.cancellation_date is None.
		"""
		_ensure_non_fixed_duration_contract_type()

		sales_order = self._create_booking_sales_order()

		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		subscription = frappe.get_doc("Subscription", sales_order.subscription)

		# Non-fixed-duration subscriptions have no cancellation_date
		self.assertIsNone(subscription.cancellation_date)

		# Termination date must be in the future; otherwise getdate(None) > getdate(past_date)
		# would be True and the old buggy code would accidentally work
		termination_date = add_days(nowdate(), 30)
		contract.terminate_contract(termination_date)

		subscription.reload()
		self.assertEqual(getdate(subscription.cancellation_date), getdate(termination_date))

	# --- Termination cancellation tests ---

	def test_cancel_termination_restores_end_date_and_allows_new_termination(self):
		sales_order = self._create_booking_sales_order()
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		original_end_date = getdate(contract.contract_end_date)

		contract.terminate_contract(add_months(nowdate(), 4))
		contract.reload()
		contract.cancel_termination()

		contract.reload()
		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		self.assertFalse(contract.termination_requested)
		self.assertEqual(getdate(contract.contract_end_date), original_end_date)
		self.assertEqual(getdate(subscription.cancellation_date), original_end_date)

		new_termination_date = add_months(nowdate(), 5)
		contract.terminate_contract(new_termination_date)

		subscription.reload()
		self.assertEqual(getdate(subscription.cancellation_date), getdate(new_termination_date))

	def test_cancel_termination_of_open_ended_contract(self):
		_ensure_non_fixed_duration_contract_type()
		sales_order = self._create_booking_sales_order()
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)

		contract.terminate_contract(add_months(nowdate(), 4))
		contract.reload()
		contract.cancel_termination()

		contract.reload()
		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		self.assertIsNone(contract.contract_end_date)
		self.assertIsNone(subscription.cancellation_date)

	def test_cancel_termination_keeps_subscription_ended_by_amendment(self):
		contract, original_subscription, amendment_start = self._amend_open_ended_contract()
		amendment_subscription = frappe.get_value(
			"Subscription",
			{"booking_contract": contract.name, "name": ("!=", original_subscription.name)},
			"name",
		)

		contract.reload()
		contract.terminate_contract(add_months(nowdate(), 5))
		contract.reload()
		contract.cancel_termination()

		original_subscription.reload()
		self.assertEqual(
			getdate(original_subscription.cancellation_date), getdate(add_days(amendment_start, -1))
		)
		self.assertIsNone(frappe.db.get_value("Subscription", amendment_subscription, "cancellation_date"))

	def test_cancel_termination_on_the_day_an_amendment_ended_the_original_subscription(self):
		contract, original_subscription, amendment_start = self._amend_open_ended_contract()
		original_end = add_days(amendment_start, -1)

		contract.reload()
		contract.terminate_contract(original_end)
		contract.reload()
		contract.cancel_termination()

		original_subscription.reload()
		self.assertEqual(getdate(original_subscription.cancellation_date), getdate(original_end))

	def test_terminating_an_amendment_stops_its_subscription(self):
		"""Issue #209: the amendment's subscription is linked to the original contract, and
		terminating the amendment must still stop it."""
		contract, original_subscription, amendment_start = self._amend_open_ended_contract()
		amendment = frappe.get_doc("Booking Contract", {"amended_contract": contract.name})
		amendment_subscription = frappe.get_value(
			"Subscription",
			{"booking_contract": contract.name, "name": ("!=", original_subscription.name)},
			"name",
		)
		termination_date = getdate(add_months(nowdate(), 3))

		amendment.terminate_contract(str(termination_date))

		self.assertEqual(
			getdate(frappe.db.get_value("Subscription", amendment_subscription, "cancellation_date")),
			termination_date,
		)
		# The subscription ended by the amendment keeps its own end
		original_subscription.reload()
		self.assertEqual(
			getdate(original_subscription.cancellation_date), getdate(add_days(amendment_start, -1))
		)
		for name in (contract.name, amendment.name):
			terminated = frappe.get_doc("Booking Contract", name)
			self.assertTrue(terminated.termination_requested, name)
			self.assertEqual(getdate(terminated.contract_end_date), termination_date, name)

		# A second termination of either contract is refused
		amendment.reload()
		self.assertRaises(frappe.ValidationError, amendment.terminate_contract, nowdate())

		# Cancelling the termination from the amendment resumes the subscription
		amendment.cancel_termination()
		self.assertIsNone(frappe.db.get_value("Subscription", amendment_subscription, "cancellation_date"))
		for name in (contract.name, amendment.name):
			resumed = frappe.get_doc("Booking Contract", name)
			self.assertFalse(resumed.termination_requested, name)
			self.assertIsNone(resumed.contract_end_date, name)

	def _amend_inside_an_ordered_period(self, invoice_first_order, signatory=None):
		"""Open-ended contract started 10 days ago, amended from today: returns the first order."""
		_ensure_non_fixed_duration_contract_type()
		# The default test price list is in INR: order in the currency of the company's debtors
		contract = self._create_contract_directly(
			contract_type="Non-Fixed Duration Booking",
			fixed_duration=0,
			minimum_duration=0,
			contract_start_date=add_days(nowdate(), -10),
			recurring_rate=300,
		)
		contract.submit()
		contract.validate_contract()
		first_order = frappe.get_doc("Sales Order", {"booking_contract": contract.name, "docstatus": 1})
		invoiced = frappe.db.exists("Sales Invoice Item", {"sales_order": first_order.name, "docstatus": 1})
		if invoice_first_order and not invoiced:
			invoice = make_sales_invoice(first_order.name)
			# Contract orders take the INR test price list, unlike the company's debtors account
			invoice.debit_to = _ensure_receivable_account(invoice.company, invoice.currency)
			invoice.insert().submit()
		self.assertEqual(bool(invoiced or invoice_first_order), invoice_first_order)

		amendment = frappe.copy_doc(contract)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = nowdate()
		amendment.insert(ignore_permissions=True)
		amendment.submit()

		if signatory:
			frappe.set_user(signatory)
		try:
			# Orders take the INR test price list: no rate fetched online, which a portal user may not do
			with (
				patch("erpnext.controllers.accounts_controller.get_exchange_rate", return_value=1),
				patch("erpnext.stock.get_item_details.get_exchange_rate", return_value=1),
			):
				frappe.get_doc("Booking Contract", amendment.name).validate_contract()
		finally:
			frappe.set_user("Administrator")

		return first_order

	def _make_portal_signatory(self):
		return (
			frappe.get_doc(
				{
					"doctype": "User",
					"email": f"signatory-{frappe.generate_hash(length=8)}@example.com",
					"first_name": "Signatory",
					"user_type": "Website User",
					"send_welcome_email": 0,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _assert_unused_days_credited(self, first_order):
		invoice = frappe.db.get_value(
			"Sales Invoice Item", {"sales_order": first_order.name, "docstatus": 1}, "parent"
		)
		credit_note = frappe.get_doc("Sales Invoice", {"return_against": invoice, "is_return": 1})
		self.assertEqual(credit_note.docstatus, 0)
		self.assertEqual(getdate(credit_note.from_date), getdate(nowdate()))
		self.assertEqual(getdate(credit_note.to_date), getdate(first_order.to_date))
		self.assertLess(credit_note.net_total, 0)

	def _assert_order_lowered(self, first_order):
		lowered = frappe.get_doc("Sales Order", first_order.name)
		self.assertEqual(getdate(lowered.to_date), getdate(add_days(nowdate(), -1)))
		self.assertLess(lowered.net_total, first_order.net_total)

	def test_amendment_signed_on_desk_credits_the_invoiced_days(self):
		"""Issue #212: the days of an invoiced period after the amendment start are credited."""
		self._assert_unused_days_credited(self._amend_inside_an_ordered_period(invoice_first_order=True))

	def test_amendment_signed_on_portal_credits_the_invoiced_days(self):
		first_order = self._amend_inside_an_ordered_period(
			invoice_first_order=True, signatory=self._make_portal_signatory()
		)
		self._assert_unused_days_credited(first_order)

	def test_amendment_signed_on_desk_lowers_the_order_not_invoiced(self):
		"""Issue #212: an order not invoiced yet only bills the days before the amendment."""
		self._assert_order_lowered(self._amend_inside_an_ordered_period(invoice_first_order=False))

	def test_amendment_signed_on_portal_lowers_the_order_not_invoiced(self):
		first_order = self._amend_inside_an_ordered_period(
			invoice_first_order=False, signatory=self._make_portal_signatory()
		)
		self._assert_order_lowered(first_order)

	def test_contract_subscription_cannot_be_resumed_directly(self):
		_ensure_non_fixed_duration_contract_type()
		sales_order = self._create_booking_sales_order()
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		termination_date = add_months(nowdate(), 4)
		contract.terminate_contract(termination_date)

		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		self.assertRaisesRegex(frappe.ValidationError, contract.name, subscription.restart_subscription)
		self.assertEqual(
			frappe.db.get_value("Subscription", subscription.name, "cancellation_date"),
			getdate(termination_date),
		)

	def test_contract_subscription_cannot_be_stopped_directly(self):
		_ensure_non_fixed_duration_contract_type()
		sales_order = self._create_booking_sales_order()

		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		self.assertRaisesRegex(
			frappe.ValidationError,
			sales_order.booking_contract,
			subscription.cancel_subscription,
			cancellation_date=add_months(nowdate(), 4),
		)
		self.assertIsNone(frappe.db.get_value("Subscription", subscription.name, "cancellation_date"))

	def test_subscription_of_cancelled_contract_can_be_stopped(self):
		_ensure_non_fixed_duration_contract_type()
		sales_order = self._create_booking_sales_order()
		frappe.get_doc("Booking Contract", sales_order.booking_contract).cancel()

		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		subscription.cancel_subscription(cancellation_date=add_months(nowdate(), 4))

		self.assertEqual(
			frappe.db.get_value("Subscription", subscription.name, "cancellation_date"),
			getdate(add_months(nowdate(), 4)),
		)

	def test_subscription_of_cancelled_fixed_term_contract_keeps_its_stop_date(self):
		"""Issue #214: saving the subscription of a fixed-term contract no longer puts the
		contract end back in place of the date it was stopped on."""
		contract = self._create_contract_directly(contract_start_date=add_months(nowdate(), -2))
		contract.submit()
		contract.validate_contract()
		contract.reload()
		contract.cancel()

		cancellation_date = getdate(add_months(nowdate(), 4))
		subscription = frappe.get_doc("Subscription", {"booking_contract": contract.name})
		subscription.cancel_subscription(cancellation_date=cancellation_date)

		self.assertEqual(
			getdate(frappe.db.get_value("Subscription", subscription.name, "cancellation_date")),
			cancellation_date,
		)

	def test_fixed_term_subscription_ended_by_amendment_keeps_its_end_on_save(self):
		"""Issue #214: the original subscription stopped by an amendment keeps that date when
		saved again, instead of billing alongside the amendment until the contract end."""
		contract = self._create_contract_directly(contract_start_date=add_months(nowdate(), -2))
		contract.submit()
		contract.validate_contract()
		subscription = frappe.get_doc(
			"Subscription", frappe.db.get_value("Subscription", {"booking_contract": contract.name})
		)
		self.assertEqual(getdate(subscription.cancellation_date), getdate(contract.contract_end_date))

		amendment_start = add_days(nowdate(), 30)
		amendment = frappe.copy_doc(contract)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = amendment_start
		amendment.insert(ignore_permissions=True)
		amendment.submit()
		amendment.validate_contract()

		subscription.reload()
		self.assertEqual(getdate(subscription.cancellation_date), getdate(add_days(amendment_start, -1)))
		subscription.save()
		self.assertEqual(
			getdate(frappe.db.get_value("Subscription", subscription.name, "cancellation_date")),
			getdate(add_days(amendment_start, -1)),
		)

		# The amendment's subscription still ends with the contract
		amendment_subscription = frappe.db.get_value(
			"Subscription",
			{"booking_contract": contract.name, "name": ("!=", subscription.name)},
			"cancellation_date",
		)
		self.assertEqual(getdate(amendment_subscription), getdate(contract.contract_end_date))

	def test_subscription_without_contract_can_be_stopped_and_resumed(self):
		subscription = create_subscription(start=nowdate())
		cancellation_date = add_months(nowdate(), 4)

		subscription.cancel_subscription(cancellation_date=cancellation_date)
		self.assertEqual(
			frappe.db.get_value("Subscription", subscription.name, "cancellation_date"),
			getdate(cancellation_date),
		)

		subscription.reload()
		subscription.restart_subscription()
		self.assertIsNone(frappe.db.get_value("Subscription", subscription.name, "cancellation_date"))

	def test_cancel_termination_within_ongoing_period_ordered_in_full(self):
		# The originating sales order bills the whole period before the termination shortens it
		sales_order = self._create_booking_sales_order(delivery_date=add_days(nowdate(), -10))
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		original_end_date = getdate(contract.contract_end_date)

		contract.terminate_contract(add_days(nowdate(), 5))
		contract.reload()
		contract.cancel_termination()

		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		self.assertEqual(getdate(subscription.cancellation_date), original_end_date)

	def test_cancel_termination_refused_when_period_ordered_up_to_termination(self):
		sales_order = self._create_booking_sales_order()
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		subscription = frappe.get_doc("Subscription", sales_order.subscription)

		# The originating order bills the first period, so move on to the second one, which is
		# only ordered once the termination has shortened it
		self.addCleanup(setattr, frappe.flags, "current_date", None)
		frappe.flags.current_date = add_days(subscription.current_invoice_end, 3)
		termination_date = str(add_days(frappe.flags.current_date, 5))
		contract.terminate_contract(termination_date)
		subscription.reload()
		subscription.process()
		self.assertEqual(
			frappe.db.get_value("Sales Order", subscription.get_state_value("sales_order"), "to_date"),
			getdate(termination_date),
		)

		contract.reload()
		self.assertRaisesRegex(
			frappe.ValidationError, subscription.get_state_value("sales_order"), contract.cancel_termination
		)
		self.assertTrue(frappe.db.get_value("Booking Contract", contract.name, "termination_requested"))
		self.assertEqual(
			frappe.db.get_value("Subscription", subscription.name, "cancellation_date"),
			getdate(termination_date),
		)

	# --- Contract status scheduler tests ---

	def test_contract_not_terminated_before_end_date(self):
		contract = self._create_contract_directly(
			contract_end_date=add_days(nowdate(), 1),
		)
		contract.submit()
		frappe.db.set_value("Booking Contract", contract.name, "status", "Active")

		update_contracts_status()

		status = frappe.db.get_value("Booking Contract", contract.name, "status")
		self.assertEqual(status, "Active")

	def test_contract_terminated_after_end_date(self):
		contract = self._create_contract_directly(
			contract_end_date=add_days(nowdate(), -1),
		)
		contract.submit()
		frappe.db.set_value("Booking Contract", contract.name, "status", "Active")

		update_contracts_status()

		status = frappe.db.get_value("Booking Contract", contract.name, "status")
		self.assertEqual(status, "Terminated")

	def test_contract_termination_scheduler_idempotent(self):
		contract = self._create_contract_directly(
			contract_end_date=add_days(nowdate(), -1),
		)
		contract.submit()
		frappe.db.set_value("Booking Contract", contract.name, "status", "Active")

		update_contracts_status()
		update_contracts_status()

		status = frappe.db.get_value("Booking Contract", contract.name, "status")
		self.assertEqual(status, "Terminated")

	# --- Contact person propagation tests ---

	def test_send_to_customer_creates_the_user_of_a_new_contact(self):
		"""Issue #197: the first sending to a contact without a user must not crash."""
		email = "send.to.customer@example.com"
		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "Camille",
				"last_name": "Durand",
				"email_ids": [{"email_id": email, "is_primary": 1, "doctype": "Contact Email"}],
				"links": [
					{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}
				],
			}
		).insert(ignore_if_duplicate=True)
		contract = self._create_contract_directly(contact_person=contact.name, email=email)

		with patch("bookings.bookings.doctype.booking_contract.booking_contract.frappe.enqueue") as enqueue:
			contract.send_to_customer()

		self.assertTrue(frappe.db.exists("User", email))
		self.assertTrue(
			frappe.db.exists(
				"Bookings Portal Permission",
				{"user": email, "reference_doctype": "Customer", "reference_name": "_Test Customer"},
			)
		)
		self.assertIn("/update-password?key=", enqueue.call_args.kwargs["args"]["link"])
		self.assertEqual(
			frappe.db.get_value("Booking Contract", contract.name, "status"), "Pending Signature"
		)

	def test_contract_contact_person_propagated_to_sales_order(self):
		"""
		Issue #99: When a contract specifies a contact_person, the generated
		sales order must keep that contact — not replace it with the customer's
		default (primary/billing) contact via set_missing_values.
		"""
		secondary_contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "Pierre",
				"last_name": "Martin",
				"email_ids": [
					{"email_id": "pierre@martin.example", "is_primary": 1, "doctype": "Contact Email"}
				],
				"is_primary_contact": 0,
				"links": [
					{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}
				],
			}
		)
		secondary_contact.insert(ignore_if_duplicate=True)

		contract = self._create_contract_directly(
			contact_person=secondary_contact.name,
			email="pierre@martin.example",
			recurring_rate=100,
			contract_start_date=nowdate(),
		)
		contract.submit()
		contract.validate_contract()

		contact_person = frappe.db.get_value(
			"Sales Order", {"booking_contract": contract.name}, "contact_person"
		)
		self.assertEqual(contact_person, secondary_contact.name)

	def test_contract_contact_details_propagated_to_sales_order(self):
		"""
		Follow-up to #99: keeping contact_person is not enough. set_missing_values
		completes every contact field left blank from the customer's default contact,
		so the order ends up showing another person's name, email and mobile number.
		"""
		# The customer's default contact — give it a mobile number, so a leak shows up on
		# the order instead of being hidden by an empty field.
		default_contact = frappe.db.get_value("Contact", {"email_id": "jean@dupond.com"}, "name")
		self.assertTrue(default_contact, "the default contact fixture is missing")
		frappe.db.set_value("Contact", default_contact, "mobile_no", "+32470000000")

		contract_contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "Juliette",
				"last_name": "Contrat",
				"email_ids": [
					{"email_id": "juliette@contrat.example", "is_primary": 1, "doctype": "Contact Email"}
				],
				"is_primary_contact": 0,
				"links": [
					{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}
				],
			}
		)
		contract_contact.insert(ignore_if_duplicate=True)

		contract = self._create_contract_directly(
			contact_person=contract_contact.name,
			email="juliette@contrat.example",
			recurring_rate=100,
			contract_start_date=nowdate(),
		)
		contract.submit()
		contract.validate_contract()

		sales_order = frappe.get_doc("Sales Order", {"booking_contract": contract.name})

		self.assertEqual(sales_order.contact_person, contract_contact.name)
		self.assertEqual(sales_order.contact_display, "Juliette Contrat")
		self.assertEqual(sales_order.contact_email, "juliette@contrat.example")
		self.assertFalse(sales_order.contact_mobile)

		# The subscription carries the contact into every invoice of the contract. Fields
		# left blank by the contract's contact are still refilled from the default contact
		# on the invoice, because get_mapped_doc skips empty strings.
		subscription = frappe.db.get_value(
			"Subscription",
			{"booking_contract": contract.name},
			["contact_person", "contact_email"],
			as_dict=True,
		)

		self.assertEqual(subscription.contact_person, contract_contact.name)
		self.assertEqual(subscription.contact_email, "juliette@contrat.example")

	# --- Credit allocation rule auto-creation tests ---

	def test_credit_rules_created_from_contract_type(self):
		"""BCARs are auto-created from the contract type's credit rules on insert."""
		credit_type = _ensure_booking_credit_type("_Test Coworking Pass")

		contract_type = frappe.get_doc("Booking Contract Type", "Monthly Office Booking")
		contract_type.append(
			"booking_credit_rules",
			{
				"booking_credit_type": credit_type,
				"recurrence": "Every Month",
				"quantity": 10,
				"expiration_days": 30,
			},
		)
		contract_type.save()
		self.addCleanup(_clear_contract_type_credit_rules, contract_type)

		contract = self._create_contract_directly()

		bcars = frappe.get_all(
			"Booking Credit Allocation Rule",
			filters={"booking_contract": contract.name},
			fields=[
				"booking_credit_type",
				"recurrence",
				"quantity",
				"expiration_days",
				"customer",
				"start_date",
			],
		)
		self.assertEqual(len(bcars), 1)
		self.assertEqual(bcars[0].booking_credit_type, credit_type)
		self.assertEqual(bcars[0].recurrence, "Every Month")
		self.assertEqual(bcars[0].quantity, 10)
		self.assertEqual(bcars[0].expiration_days, 30)
		self.assertEqual(bcars[0].customer, contract.customer)
		self.assertEqual(getdate(bcars[0].start_date), getdate(contract.contract_start_date))

	def test_no_credit_rules_when_type_has_none(self):
		"""No BCARs are created when the contract type has no credit rules."""
		contract = self._create_contract_directly()

		bcars = frappe.get_all(
			"Booking Credit Allocation Rule",
			filters={"booking_contract": contract.name},
		)
		self.assertEqual(len(bcars), 0)

	def test_submit_cancel_only_affects_own_bcars(self):
		"""Submit/cancel only touches BCARs linked to this contract, not all."""
		credit_type = _ensure_booking_credit_type("_Test Submit Cancel Pass")

		# Create a standalone BCAR not linked to any contract
		standalone = frappe.get_doc(
			{
				"doctype": "Booking Credit Allocation Rule",
				"customer": "_Test Customer",
				"booking_credit_type": credit_type,
				"recurrence": "Once",
				"quantity": 1,
				"start_date": nowdate(),
			}
		)
		standalone.insert(ignore_permissions=True)

		# Create contract type with a credit rule
		contract_type = frappe.get_doc("Booking Contract Type", "Monthly Office Booking")
		contract_type.append(
			"booking_credit_rules",
			{
				"booking_credit_type": credit_type,
				"recurrence": "Once",
				"quantity": 5,
			},
		)
		contract_type.save()
		self.addCleanup(_clear_contract_type_credit_rules, contract_type)
		self.addCleanup(lambda: standalone.delete())

		contract = self._create_contract_directly(
			contract_start_date=nowdate(),
			email="jean@dupond.com",
			recurring_rate=100,
		)
		contract.submit()

		# The contract's BCAR should be submitted, the standalone should remain draft
		standalone.reload()
		self.assertEqual(standalone.docstatus, 0)

		contract_bcars = frappe.get_all(
			"Booking Credit Allocation Rule",
			filters={"booking_contract": contract.name, "docstatus": 1},
		)
		self.assertEqual(len(contract_bcars), 1)

		# Cancel the contract — only its BCARs should be cancelled
		contract.cancel()
		standalone.reload()
		self.assertEqual(standalone.docstatus, 0)

	# --- Recurring credit allocation (issue #186) ---

	def _append_monthly_credit_rule(self, contract_type_name, credit_type_label, quantity=4):
		credit_type = _ensure_booking_credit_type(credit_type_label)
		contract_type = frappe.get_doc("Booking Contract Type", contract_type_name)
		contract_type.append(
			"booking_credit_rules",
			{"booking_credit_type": credit_type, "recurrence": "Every Month", "quantity": quantity},
		)
		contract_type.save()
		self.addCleanup(_clear_contract_type_credit_rules, contract_type)
		return credit_type

	def test_recurring_credit_rule_linked_to_subscription(self):
		"""A credit rule generated from the contract type must be linked to the
		contract's subscription; otherwise automatic_booking_credit_allocation never
		re-processes it and recurring credits are granted only once."""
		self._append_monthly_credit_rule("Monthly Office Booking", "_Test Recurring Pass")

		contract = self._create_contract_directly(
			contract_start_date=nowdate(),
			recurring_rate=100,
		)
		contract.submit()
		contract.validate_contract()

		subscription = frappe.db.get_value("Sales Order", {"booking_contract": contract.name}, "subscription")
		self.assertTrue(subscription)

		rules = frappe.get_all(
			"Booking Credit Allocation Rule",
			filters={"booking_contract": contract.name},
			fields=["name", "subscription"],
		)
		self.assertEqual(len(rules), 1)
		self.assertEqual(rules[0].subscription, subscription)

	def test_recurring_credit_reallocated_on_next_billing_period(self):
		"""Once linked, the rule grants credits again when the subscription processes a
		new period — not just once on submit."""
		self._append_monthly_credit_rule("Monthly Office Booking", "_Test Recurring Renew Pass")

		contract = self._create_contract_directly(
			contract_start_date=nowdate(),
			recurring_rate=100,
		)
		contract.submit()
		contract.validate_contract()

		rule_name = frappe.db.get_value(
			"Booking Credit Allocation Rule", {"booking_contract": contract.name}, "name"
		)
		credits = frappe.get_all("Booking Credit", filters={"allocation_rule": rule_name}, pluck="name")
		self.assertEqual(len(credits), 1)

		# Pretend the initial grant happened during the previous period so today is due again.
		frappe.db.set_value("Booking Credit", credits[0], "date", add_months(nowdate(), -1))

		subscription = frappe.get_doc(
			"Subscription",
			frappe.db.get_value("Sales Order", {"booking_contract": contract.name}, "subscription"),
		)
		automatic_booking_credit_allocation(subscription)

		credits = frappe.get_all("Booking Credit", filters={"allocation_rule": rule_name})
		self.assertEqual(len(credits), 2)

	def test_amendment_relinks_and_cancels_previous_credit_rules(self):
		"""Amending a contract must cancel the previous contract's credit rules and link
		the amendment's own rules to the new subscription."""
		frappe.get_doc(
			{
				"doctype": "Booking Contract Type",
				"contract_type": "Amendable Credit Booking",
				"contract_template": "Lorem Ipsum {{ doc.name }}",
				"amendment_template": "Avenant {{ doc.name }}",
				"fixed_duration": 0,
				"minimum_duration": 0,
				"prior_notice": 1,
				"recurring_billing_item": "_Test Booking Item",
				"billing_recurrence": "Monthly",
			}
		).insert(ignore_if_duplicate=True)
		self._append_monthly_credit_rule("Amendable Credit Booking", "_Test Amendment Pass")

		contract = self._create_contract_directly(
			contract_type="Amendable Credit Booking",
			fixed_duration=0,
			minimum_duration=0,
			# Anchor the monthly credit rule on today: a start date derived with
			# add_months() can clip to a shorter month (e.g. day 30) and then never
			# match a longer current month's last day (e.g. the 31st), so the rule
			# would never come due.
			contract_start_date=nowdate(),
			recurring_rate=100,
		)
		contract.submit()
		contract.validate_contract()

		original_rule = frappe.db.get_value(
			"Booking Credit Allocation Rule", {"booking_contract": contract.name}, "name"
		)
		original_subscription = frappe.db.get_value(
			"Sales Order", {"booking_contract": contract.name}, "subscription"
		)

		amendment = frappe.copy_doc(contract)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = add_days(nowdate(), 30)
		amendment.insert(ignore_permissions=True)
		amendment.submit()
		amendment.validate_contract()

		# The superseded contract's rule is cancelled.
		self.assertEqual(frappe.db.get_value("Booking Credit Allocation Rule", original_rule, "docstatus"), 2)

		# The amendment's own rule is linked to a live subscription, not the cancelled one.
		amendment_rules = frappe.get_all(
			"Booking Credit Allocation Rule",
			filters={"booking_contract": amendment.name, "docstatus": 1},
			fields=["name", "subscription"],
		)
		self.assertEqual(len(amendment_rules), 1)
		self.assertTrue(amendment_rules[0].subscription)
		self.assertNotEqual(amendment_rules[0].subscription, original_subscription)

		# The amendment grants its initial credit exactly once (linking must not double up).
		amendment_credits = frappe.get_all(
			"Booking Credit", filters={"allocation_rule": amendment_rules[0].name}
		)
		self.assertEqual(len(amendment_credits), 1)

	def test_amendment_does_not_create_duplicate_deposit(self):
		"""
		Issue #188: Validating an amendment must not create a second security deposit
		and add it as a fee on the sales order when the deposit from the original
		contract is already held.

		Regression: deposit and one_time_fees are hidden on amendments by depends_on
		but lacked no_copy, so frm.copy_doc copied the values into the amendment form,
		and create_sales_order acted on them without distinguishing the amendment case.
		"""
		START = add_months(nowdate(), -2)
		setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Office")

		# Create a contract with a deposit
		contract = self._create_contract_directly(
			contract_start_date=START,
			recurring_rate=100,
			one_time_fees=200,
		)
		contract.add_deposits(deposit_type="Office", amount=500)
		contract.submit()
		contract.validate_contract()

		# Confirm a deposit was created for the original contract
		original_deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": contract.name, "docstatus": 1},
		)
		self.assertEqual(len(original_deposits), 1)

		# Create an amendment the same way the desk "Amend contract" button does:
		# frm.copy_doc drops no_copy fields, unlike frappe.copy_doc's default
		amendment = frappe.copy_doc(contract, ignore_no_copy=False)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = add_days(nowdate(), 30)
		amendment.insert(ignore_permissions=True)

		# The one_time_fees should NOT have been copied
		self.assertFalse(amendment.one_time_fees)

		amendment.submit()
		amendment.validate_contract()

		# Confirm no new deposit was created for the amendment
		amendment_deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": amendment.name, "docstatus": 1},
		)
		self.assertEqual(len(amendment_deposits), 0)

		# The original contract's deposit should still exist and be untouched
		original_deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": contract.name, "docstatus": 1},
		)
		self.assertEqual(len(original_deposits), 1)

		# A key handed over mid-contract is added on the signed amendment and held with the original's
		amendment.add_deposits(deposit_type="Office", amount=50)
		self.assertEqual(sorted(d.amount for d in contract.get_deposits()), [50, 500])
		self.assertEqual(amendment.deposit, 550)

	def test_amendment_charges_the_deposits_added_before_its_signature(self):
		deposit_account = setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Key")
		contract = self._create_contract_directly(
			contract_start_date=add_months(nowdate(), -2), recurring_rate=100
		)
		contract.submit()
		contract.validate_contract()

		amendment, other_amendment = (self._draft_amendment(contract, days) for days in (30, 40))
		amendment.add_deposits(deposit_type="Key", amount=50)
		# Until it is signed, the draft is only the amendment's: no other contract prints or holds it
		self.assertEqual([(d.amount, d.docstatus) for d in amendment.get_deposits()], [(50, 0)])
		self.assertEqual((contract.get_deposits(), other_amendment.deposit), ([], 0))

		amendment.submit()
		amendment.validate_contract()

		deposit = frappe.get_doc("Booking Deposit", {"booking_contract": amendment.name})
		self.assertEqual(deposit.docstatus, 1)
		amendment_order = frappe.get_doc("Sales Order", deposit.sales_order)
		self.assertEqual(
			[tax.tax_amount for tax in amendment_order.taxes if tax.account_head == deposit_account], [50]
		)
		self.assertEqual(contract.deposit, 50)

	def _draft_amendment(self, contract, days_from_now):
		amendment = frappe.copy_doc(contract, ignore_no_copy=False)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = add_days(nowdate(), days_from_now)
		amendment.docstatus = 0
		amendment.insert(ignore_permissions=True)
		return amendment

	def test_type_deposits_are_drafts_charged_on_the_first_order(self):
		deposit_account = setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Office")
		make_deposit_type("Key")
		_set_contract_type_deposits(
			[{"deposit_type": "Office", "amount": 500}, {"deposit_type": "Key", "amount": 50}]
		)

		contract = self._create_contract_directly(
			contract_start_date=add_months(nowdate(), -1), recurring_rate=100
		)
		self.assertEqual(
			sorted(
				(d.deposit_type, d.amount, d.docstatus)
				for d in frappe.get_all(
					"Booking Deposit",
					filters={"booking_contract": contract.name},
					fields=["deposit_type", "amount", "docstatus"],
				)
			),
			[("Key", 50, 0), ("Office", 500, 0)],
		)

		contract.submit()
		contract.validate_contract()

		sales_order = frappe.get_doc("Sales Order", {"booking_contract": contract.name})
		self.assertEqual(
			sorted(tax.tax_amount for tax in sales_order.taxes if tax.account_head == deposit_account),
			[50, 500],
		)
		deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": contract.name, "docstatus": 1},
			fields=["deposit_type", "amount", "sales_order", "status"],
		)
		self.assertEqual(sorted((d.deposit_type, d.amount) for d in deposits), [("Key", 50), ("Office", 500)])
		self.assertEqual({(d.sales_order, d.status) for d in deposits}, {(sales_order.name, "Requested")})

	def test_contract_template_prints_the_total_deposit(self):
		make_deposit_type("Office")
		make_deposit_type("Key")
		frappe.get_doc(
			{
				"doctype": "Booking Contract Type",
				"contract_type": "Booking With Legacy Deposit Template",
				"contract_template": "Deposit: {{ doc.deposit }}",
				"fixed_duration": 1,
				"contract_duration": 12,
				"recurring_billing_item": "_Test Booking Item",
				"billing_recurrence": "Monthly",
			}
		).insert(ignore_if_duplicate=True)

		contract = self._create_contract_directly(
			contract_type="Booking With Legacy Deposit Template", recurring_rate=100
		)
		contract.add_deposits(deposit_type="Office", amount=500)
		contract.add_deposits(deposit_type="Key", amount=50)
		contract.save()

		self.assertEqual(contract.contract, "Deposit: 550.0")
		# The notification email template is rendered with the contract as a dict
		self.assertEqual(contract.as_dict()["deposit"], 550)

	def test_deposits_need_a_positive_amount(self):
		make_deposit_type("Office")
		contract = self._create_contract_directly()

		with self.assertRaises(frappe.ValidationError):
			contract.add_deposits(deposit_type="Office", amount=0)

		with self.assertRaises(frappe.ValidationError):
			_set_contract_type_deposits([{"deposit_type": "Office", "amount": 0}])

	def test_deposits_added_after_submit_are_not_charged_on_the_order(self):
		deposit_account = setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Office")
		make_deposit_type("Key", 50)
		contract = self._create_contract_directly(
			contract_start_date=add_months(nowdate(), -1), recurring_rate=100
		)
		contract.add_deposits(deposit_type="Office", amount=500)
		contract.submit()

		# The submitted contract text no longer changes: a deposit added before signature is paid on its own
		contract.add_deposits(deposit_type="Key", amount=50)
		with self.assertRaises(frappe.ValidationError):
			contract.make_deposit("Key", 50).insert()

		contract.validate_contract()

		sales_order = frappe.get_doc("Sales Order", {"booking_contract": contract.name})
		self.assertEqual(
			[tax.tax_amount for tax in sales_order.taxes if tax.account_head == deposit_account], [500]
		)
		deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": contract.name},
			fields=["deposit_type", "docstatus", "sales_order"],
		)
		self.assertEqual(
			sorted((d.deposit_type, d.docstatus, d.sales_order) for d in deposits),
			[("Key", 1, None), ("Office", 1, sales_order.name)],
		)

	def test_draft_deposits_go_with_their_unsigned_contract(self):
		setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Office")
		submitted = self._create_contract_directly()
		submitted.add_deposits(deposit_type="Office", amount=500)
		submitted.submit()
		draft = self._create_contract_directly()
		draft.add_deposits(deposit_type="Office", amount=500)
		discarded = self._create_contract_directly()
		discarded.add_deposits(deposit_type="Office", amount=500)

		submitted.cancel()
		draft.delete()
		discarded.discard()

		self.assertFalse(
			frappe.get_all(
				"Booking Deposit",
				filters={"booking_contract": ("in", [submitted.name, draft.name, discarded.name])},
			)
		)
		with self.assertRaises(frappe.ValidationError):
			discarded.add_deposits(deposit_type="Office", amount=500)

	def test_legacy_single_deposits_are_migrated_to_typed_deposits(self):
		contract = self._create_contract_directly(recurring_rate=100)
		contract.submit()
		_set_legacy_column("Booking Contract Type", "Monthly Office Booking", "deposit", 500)
		_set_legacy_column("Booking Contract", contract.name, "deposit", 300)

		cancelled_order = make_sales_order()
		cancelled_order.cancel()
		sales_order = make_sales_order()
		deposit = frappe.get_doc(
			{
				"doctype": "Booking Deposit",
				"customer": "_Test Customer",
				"company": sales_order.company,
				"amount": 300,
				"posting_date": nowdate(),
			}
		).insert(ignore_permissions=True)
		deposit.submit()
		for order in (cancelled_order, sales_order):
			_set_legacy_column("Sales Order", order.name, "booking_deposit", deposit.name)
		# Paid before the upgrade, but the former sync left the deposit requested
		invoice = make_sales_invoice(sales_order.name)
		invoice.insert()
		invoice.submit()
		get_payment_entry("Sales Invoice", invoice.name).submit()

		migrate_booking_deposits_to_types.execute()

		default_type = migrate_booking_deposits_to_types.get_default_deposit_type()
		contract_type = frappe.get_doc("Booking Contract Type", "Monthly Office Booking")
		self.assertEqual(
			[(row.deposit_type, row.amount) for row in contract_type.deposits], [(default_type, 500)]
		)
		# Unsigned, so its deposit waits as a draft to be charged on the first order
		self.assertEqual(
			[
				(d.deposit_type, d.amount, d.docstatus)
				for d in frappe.get_all(
					"Booking Deposit",
					filters={"booking_contract": contract.name},
					fields=["deposit_type", "amount", "docstatus"],
				)
			],
			[(default_type, 300, 0)],
		)
		self.assertEqual(
			frappe.db.get_value("Booking Deposit", deposit.name, ["deposit_type", "sales_order", "status"]),
			(default_type, sales_order.name, "Paid"),
		)

	def test_signing_deposits_need_a_deposit_account(self):
		company = erpnext.get_default_company()
		make_deposit_type("Office")
		frappe.db.set_value("Company", company, "booking_deposit_account", None)

		contract = self._create_contract_directly()
		contract.add_deposits(deposit_type="Office", amount=500)

		with self.assertRaises(frappe.ValidationError):
			contract.submit()

	def test_deposits_added_after_signature_are_paid_through_journal_entries(self):
		deposit_account = setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Key", 50)
		contract = self._create_contract_directly(
			contract_start_date=add_months(nowdate(), -1), recurring_rate=100
		)
		contract.submit()
		contract.validate_contract()
		sales_order_total = frappe.db.get_value(
			"Sales Order", {"booking_contract": contract.name}, "grand_total"
		)

		contract.add_deposits(deposit_type="Key", amount=50, count=2, mode_of_payment="Cash")
		contract.add_deposits(deposit_type="Key", amount=50)

		deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": contract.name, "docstatus": 1},
			fields=["name", "status", "sales_order", "payment_journal_entry"],
		)
		self.assertEqual(sorted(d.status for d in deposits), ["Paid", "Paid", "Requested"])
		self.assertFalse(any(d.sales_order for d in deposits))

		paid_entries = [d.payment_journal_entry for d in deposits if d.payment_journal_entry]
		credited = frappe.get_all(
			"GL Entry",
			filters={"voucher_no": ("in", paid_entries), "account": deposit_account, "is_cancelled": 0},
			pluck="credit",
		)
		self.assertEqual(sum(credited), 100)

		# A returned key is no longer held, and a deposit cancelled by mistake can be deleted
		frappe.get_doc(
			"Booking Deposit", next(d.name for d in deposits if d.status == "Paid")
		).trigger_refund("Cash")
		mistake = frappe.get_doc("Booking Deposit", next(d.name for d in deposits if d.status == "Requested"))
		mistake.cancel()
		mistake.delete()
		self.assertEqual(contract.deposit, 50)

		# Nothing is added to the order already billed
		self.assertEqual(
			frappe.db.get_value("Sales Order", {"booking_contract": contract.name}, "grand_total"),
			sales_order_total,
		)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_portal_order_contract_holds_the_charged_deposits(self):
		"""The cart charges the contract type's deposits on the order: the contract it creates
		must hold them as Booking Deposits linked to the order, as the desk flow does,
		or they can never be refunded."""
		deposit_account = setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Office")
		make_deposit_type("Key")
		_set_contract_type_deposits(
			[{"deposit_type": "Office", "amount": 500}, {"deposit_type": "Key", "amount": 50}]
		)

		sales_order = self._order_from_cart()

		self.assertEqual(
			[tax.tax_amount for tax in sales_order.taxes if tax.account_head == deposit_account], [500, 50]
		)
		deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": sales_order.booking_contract, "docstatus": 1},
			fields=["deposit_type", "amount", "sales_order"],
			order_by="amount desc",
		)
		self.assertEqual(
			[(d.deposit_type, d.amount, d.sales_order) for d in deposits],
			[("Office", 500, sales_order.name), ("Key", 50, sales_order.name)],
		)
		# The contract text the customer signs prints the deposit it was charged
		self.assertEqual(frappe.get_doc("Booking Contract", sales_order.booking_contract).deposit, 550)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_portal_order_names_a_deposit_type_already_called_a_deposit_once(self):
		deposit_account = setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Booking Deposit")
		make_deposit_type("Key")
		_set_contract_type_deposits(
			[{"deposit_type": "Booking Deposit", "amount": 500}, {"deposit_type": "Key", "amount": 50}]
		)

		sales_order = self._order_from_cart()

		self.assertEqual(
			[tax.description for tax in sales_order.taxes if tax.account_head == deposit_account],
			["Booking Deposit", "Booking Deposit - Key"],
		)
		self.assertEqual(
			sorted(
				frappe.get_all(
					"Booking Deposit",
					filters={"booking_contract": sales_order.booking_contract, "docstatus": 1},
					pluck="deposit_type",
				)
			),
			["Booking Deposit", "Key"],
		)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_portal_order_holds_what_it_charged_after_the_type_changed(self):
		setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Office")
		_set_contract_type_deposits([{"deposit_type": "Office", "amount": 500}])

		sales_order = self._order_from_cart(
			before_checkout=lambda: _set_contract_type_deposits([{"deposit_type": "Office", "amount": 700}])
		)

		deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": sales_order.booking_contract, "docstatus": 1},
			fields=["deposit_type", "amount"],
		)
		self.assertEqual([(d.deposit_type, d.amount) for d in deposits], [("Office", 500)])

	def test_order_without_deposit_charge_holds_no_deposit(self):
		# make_sales_order's company, which the contract made from the order inherits
		setup_deposit_accounting("_Test Company")
		make_deposit_type("Office")
		_set_contract_type_deposits([{"deposit_type": "Office", "amount": 500}])

		sales_order = self._create_booking_sales_order(rate=100)

		self.assertFalse(
			frappe.get_all("Booking Deposit", filters={"booking_contract": sales_order.booking_contract})
		)

	def test_deposit_cards_name_the_invoice_settling_a_charged_deposit(self):
		make_deposit_type("Key")
		contract = self._create_contract_directly()
		# Contract orders are billed in the wrong currency on this test company: bill a plain order
		sales_order = make_sales_order(qty=2)
		deposit = contract.make_deposit("Key", 50, sales_order=sales_order.name)
		deposit.docstatus = 1
		deposit.insert()

		run_onload(contract)
		self.assertEqual(contract.get_onload().deposits[0].sales_invoice, None)

		invoices = []
		for _invoice in range(2):
			invoice = make_sales_invoice(sales_order.name)
			invoice.items[0].qty = 1
			invoice.insert()
			invoice.submit()
			invoices.append(invoice.name)

		run_onload(contract)
		self.assertEqual(contract.get_onload().deposits[0].sales_invoice, invoices[0])

	def test_order_waiving_a_deposit_by_hand_holds_only_the_charged_ones(self):
		deposit_account = setup_deposit_accounting("_Test Company")

		sales_order = self._create_booking_sales_order(
			rate=100,
			taxes=[
				{
					"charge_type": "Actual",
					"account_head": deposit_account,
					"description": "Deposit",
					"tax_amount": amount,
				}
				for amount in (500, 0, -50)
			],
		)

		self.assertEqual(
			frappe.get_all(
				"Booking Deposit",
				filters={"booking_contract": sales_order.booking_contract, "docstatus": 1},
				pluck="amount",
			),
			[500],
		)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_order_made_at_signature_takes_over_the_deposits_of_a_cancelled_order(self):
		"""Issue #196: a cart order cancelled before the signature keeps its deposits. The order made
		at the signature must take them over, not leave them on the cancelled order."""
		deposit_account = setup_deposit_accounting(erpnext.get_default_company())
		make_deposit_type("Office")
		make_deposit_type("Key")
		_set_contract_type_deposits(
			[{"deposit_type": "Office", "amount": 500}, {"deposit_type": "Key", "amount": 50}]
		)
		cancelled_order = self._order_from_cart()
		contract = frappe.get_doc("Booking Contract", cancelled_order.booking_contract)
		# The key deposit was collected before the order was cancelled
		frappe.db.set_value(
			"Booking Deposit", {"booking_contract": contract.name, "deposit_type": "Key"}, "status", "Paid"
		)
		_cancel_order(cancelled_order)
		# The contract text the customer signs still prints the deposits held
		_set_contract_type_deposits([{"deposit_type": "Office", "amount": 700}])

		contract.reload()
		contract.validate_contract()

		new_order = frappe.get_doc("Sales Order", {"booking_contract": contract.name, "docstatus": 1})
		deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": contract.name},
			fields=["deposit_type", "amount", "status", "docstatus", "sales_order"],
			order_by="amount desc",
		)
		self.assertEqual(
			[(d.deposit_type, d.amount, d.status, d.docstatus, d.sales_order) for d in deposits],
			[("Office", 500, "Requested", 1, new_order.name), ("Key", 50, "Paid", 1, new_order.name)],
		)
		# Only the deposit still to collect is charged again
		self.assertEqual(
			[tax.tax_amount for tax in new_order.taxes if tax.account_head == deposit_account], [500]
		)

	def _order_from_cart(self, before_checkout=None):
		quotation = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": "_Test Customer",
				"company": erpnext.get_default_company(),
				"order_type": "Shopping Cart",
				"recurrence_period": "Monthly",
				"items": [{"item_code": "_Test Booking Item", "qty": 1, "rate": 100}],
			}
		).insert(ignore_permissions=True)
		quotation.submit()
		if before_checkout:
			before_checkout()

		sales_order = frappe.get_doc(_make_sales_order(quotation.name, ignore_permissions=True))
		sales_order.delivery_date = add_days(nowdate(), 10)
		sales_order.insert(ignore_permissions=True)
		sales_order.submit()
		sales_order.reload()
		return sales_order

	def test_every_billing_period_rule_granted_in_base_flow(self):
		"""'Every Billing Period' rules need the subscription link at process time; the base
		flow links before the subscription's first processing, so the first period is granted."""
		credit_type = _ensure_booking_credit_type("_Test Billing Period Pass")
		contract_type = frappe.get_doc("Booking Contract Type", "Monthly Office Booking")
		contract_type.append(
			"booking_credit_rules",
			{"booking_credit_type": credit_type, "recurrence": "Every Billing Period", "quantity": 3},
		)
		contract_type.save()
		self.addCleanup(_clear_contract_type_credit_rules, contract_type)

		contract = self._create_contract_directly(contract_start_date=nowdate(), recurring_rate=100)
		contract.submit()
		contract.validate_contract()

		rule_name = frappe.db.get_value(
			"Booking Credit Allocation Rule", {"booking_contract": contract.name}, "name"
		)
		credits = frappe.get_all("Booking Credit", filters={"allocation_rule": rule_name})
		self.assertEqual(len(credits), 1)

	def test_amendment_every_billing_period_grants_first_period(self):
		"""An immediately-effective amendment with an 'Every Billing Period' rule must grant
		the first period's credit, even though the rule is linked only after the
		subscription's creation-time processing has already run."""
		frappe.get_doc(
			{
				"doctype": "Booking Contract Type",
				"contract_type": "Amendable Billing Period Booking",
				"contract_template": "Lorem Ipsum {{ doc.name }}",
				"amendment_template": "Avenant {{ doc.name }}",
				"fixed_duration": 0,
				"minimum_duration": 0,
				"prior_notice": 1,
				"recurring_billing_item": "_Test Booking Item",
				"billing_recurrence": "Monthly",
			}
		).insert(ignore_if_duplicate=True)

		credit_type = _ensure_booking_credit_type("_Test Amendment Billing Period Pass")
		contract_type = frappe.get_doc("Booking Contract Type", "Amendable Billing Period Booking")
		contract_type.append(
			"booking_credit_rules",
			{"booking_credit_type": credit_type, "recurrence": "Every Billing Period", "quantity": 2},
		)
		contract_type.save()
		self.addCleanup(_clear_contract_type_credit_rules, contract_type)

		contract = self._create_contract_directly(
			contract_type="Amendable Billing Period Booking",
			fixed_duration=0,
			minimum_duration=0,
			contract_start_date=add_months(nowdate(), -2),
			recurring_rate=100,
		)
		contract.submit()
		contract.validate_contract()

		amendment = frappe.copy_doc(contract)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = nowdate()
		amendment.insert(ignore_permissions=True)
		amendment.submit()
		amendment.validate_contract()

		amendment_rule = frappe.db.get_value(
			"Booking Credit Allocation Rule", {"booking_contract": amendment.name, "docstatus": 1}, "name"
		)
		credits = frappe.get_all("Booking Credit", filters={"allocation_rule": amendment_rule})
		self.assertEqual(len(credits), 1)

	# --- Minimum termination date tests ---

	def test_credit_rule_stops_allocating_after_contract_end_date(self):
		"""A rule bound to a contract must stop allocating once that contract has ended.

		Regression: the contract's end date was read from a field the query never fetched,
		so contract-bound rules always fell back to a rolling two-year horizon and kept
		granting credits for fixed-duration and terminated contracts alike.
		"""
		credit_type = _ensure_booking_credit_type("_Test Ended Contract Credit")

		def make_rule(contract):
			rule = frappe.get_doc(
				{
					"doctype": "Booking Credit Allocation Rule",
					"customer": contract.customer,
					"booking_credit_type": credit_type,
					"recurrence": "Every Day",
					"quantity": 1,
					"start_date": add_months(nowdate(), -1),
					"booking_contract": contract.name,
				}
			)
			rule.insert(ignore_permissions=True)
			return rule

		ended = self._create_contract_directly(contract_end_date=add_days(nowdate(), -10))
		self.assertFalse(make_rule(ended).credits_are_due())

		open_ended = self._create_contract_directly(fixed_duration=0, minimum_duration=0)
		self.assertTrue(make_rule(open_ended).credits_are_due())

	def test_minimum_termination_date_boundaries(self):
		# Start, minimum months, notice months, request date, inclusive termination date.
		cases = [
			("2025-09-28", 3, 1, "2025-10-10", "2025-12-27"),
			("2025-09-28", 3, 1, "2025-12-10", "2026-01-10"),
			("2025-09-28", 3, 1, "2026-01-10", "2026-02-10"),
			("2025-09-28", 0, 1, "2025-10-10", "2025-11-10"),
			("2025-09-28", 3, 0, "2025-10-10", "2025-12-27"),
			("2025-09-28", 0, 0, "2025-10-10", "2025-10-10"),
			("2025-09-28", 3, 0, "2026-01-10", "2026-01-10"),
			("2025-09-28", 3, 1, "2025-11-27", "2025-12-27"),
			("2025-09-28", 3, 0, "2025-12-27", "2025-12-27"),
			("2025-01-31", 1, 0, "2025-02-01", "2025-02-27"),
			("2024-01-31", 1, 0, "2024-02-01", "2024-02-28"),
			("2024-02-29", 12, 0, "2024-03-01", "2025-02-27"),
			("2023-09-28", 0, 1, "2024-01-31", "2024-02-29"),
			("2024-09-28", 0, 1, "2025-01-31", "2025-02-28"),
		]
		for start, minimum, notice, request_date, expected in cases:
			with self.subTest(start=start, minimum=minimum, notice=notice, request_date=request_date):
				contract = frappe.new_doc("Booking Contract")
				contract.update(
					dict(
						contract_start_date=start,
						minimum_duration=minimum,
						prior_notice=notice,
						fixed_duration=0,
					)
				)
				with patch.dict(frappe.flags, current_date=request_date):
					self.assertEqual(contract.get_minimum_termination_date(), getdate(expected))
					self.assertEqual(contract.get_termination_date(), getdate(expected))

	def test_fixed_duration_termination_date_preserved(self):
		contract = frappe.new_doc("Booking Contract")
		contract.update(
			dict(
				fixed_duration=1,
				contract_start_date="2025-09-28",
				contract_end_date="2026-09-27",
				minimum_duration=3,
				prior_notice=1,
			)
		)
		with patch.dict(frappe.flags, current_date="2025-10-10"):
			self.assertEqual(getdate(contract.get_termination_date()), getdate("2026-09-27"))

	def _create_monthly_termination_contract(self):
		period = frappe.get_doc("Recurrence Period", "Monthly")
		period.generate_invoice_at_period_start = 1
		period.save()
		contract_type = frappe.get_doc("Booking Contract Type", "Monthly Office Booking")
		contract_type.update(dict(fixed_duration=0, minimum_duration=3, prior_notice=1))
		contract_type.save()
		contract = self._create_contract_directly(
			contract_start_date="2025-09-28", fixed_duration=0, minimum_duration=3, recurring_rate=300
		)
		contract.submit()
		contract.validate_contract()
		return contract

	def test_portal_termination_cancels_subscription_at_calculated_date(self):
		with patch.dict(frappe.flags, current_date="2025-09-28"):
			contract = self._create_monthly_termination_contract()
		with patch.dict(frappe.flags, current_date="2025-10-10"):
			with patch(
				"bookings.ui.utils.get_party",
				return_value=frappe.get_doc("Customer", contract.customer),
			):
				self.assertEqual(get_minimum_termination_date(contract.name), getdate("2025-12-27"))
			# The portal clamps an earlier requested date to the shared minimum.
			self.assertEqual(terminate_contract(contract.name, "2025-12-01"), getdate("2025-12-27"))
		contract.reload()
		self.assertEqual(contract.contract_end_date, getdate("2025-12-27"))
		self.assertTrue(contract.termination_requested)
		subscription = frappe.get_doc("Subscription", {"booking_contract": contract.name})
		self.assertEqual(subscription.cancellation_date, getdate("2025-12-27"))
		self._assert_final_monthly_order(subscription)

	def test_portal_termination_refused_to_another_customer(self):
		with patch.dict(frappe.flags, current_date="2025-09-28"):
			contract = self._create_monthly_termination_contract()

		user = "test_contract_stranger_210@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "Stranger", "user_type": "Website User"}
			).insert(ignore_permissions=True)

		with (
			patch.dict(frappe.flags, current_date="2025-10-10"),
			patch("bookings.ui.utils.get_party", return_value=frappe._dict(name="_Test Other Customer 210")),
			self.set_user(user),
		):
			self.assertRaises(frappe.PermissionError, terminate_contract, contract.name, "2025-12-01")

		contract.reload()
		self.assertFalse(contract.termination_requested)

	def _assert_final_monthly_order(self, subscription):
		for billing_date in ("2025-10-28", "2025-11-28"):
			with patch.dict(frappe.flags, current_date=billing_date):
				subscription.process()
		orders = frappe.get_all(
			"Sales Order",
			filters={"subscription": subscription.name},
			fields=["name", "from_date", "to_date", "net_total"],
			order_by="from_date",
		)
		self.assertEqual(len(orders), 3)
		self.assertEqual(orders[-1].from_date, getdate("2025-11-28"))
		self.assertEqual(orders[-1].to_date, getdate("2025-12-27"))
		self.assertEqual(orders[-1].net_total, 300)
		with patch.dict(frappe.flags, current_date="2025-12-28"):
			subscription.process()
		self.assertEqual(
			frappe.get_all(
				"Sales Order",
				filters={"subscription": subscription.name},
				fields=["name", "from_date", "to_date", "net_total"],
				order_by="from_date",
			),
			orders,
		)

	# --- Additional recurring items (issue #144) ---

	def test_additional_items_amount_computed_on_validate(self):
		contract = self._create_contract_directly(
			contract_start_date=nowdate(),
			recurring_rate=100,
			additional_items=[
				{"item_code": "_Test Annex Parking", "qty": 2, "rate": 50},
			],
		)
		self.assertEqual(contract.additional_items[0].amount, 100)
		self.assertEqual(contract.total_recurring_amount, 200)

	def test_total_recurring_amount_matches_recurring_rate_when_no_annex(self):
		contract = self._create_contract_directly(
			contract_start_date=nowdate(),
			recurring_rate=350,
		)
		self.assertEqual(contract.total_recurring_amount, 350)

	def test_additional_items_flow_into_subscription(self):
		"""
		Issue #144: Each additional recurring item must produce its own
		Sales Order line AND survive into the generated Subscription so
		it is invoiced on each recurrence period.
		"""
		contract = self._create_contract_directly(
			contract_start_date=nowdate(),
			recurring_rate=100,
			additional_items=[
				{"item_code": "_Test Annex Parking", "qty": 1, "rate": 50},
				{"item_code": "_Test Annex Storage", "qty": 2, "rate": 30},
			],
		)
		contract.submit()
		contract.validate_contract()

		sales_order_name = frappe.db.get_value("Sales Order", {"booking_contract": contract.name})
		sales_order = frappe.get_doc("Sales Order", sales_order_name)

		annex_codes = {"_Test Annex Parking", "_Test Annex Storage"}
		so_annex = {item.item_code: item for item in sales_order.items if item.item_code in annex_codes}
		self.assertEqual(set(so_annex.keys()), annex_codes)
		self.assertEqual(so_annex["_Test Annex Parking"].qty, 1)
		self.assertEqual(so_annex["_Test Annex Parking"].rate, 50)
		self.assertEqual(so_annex["_Test Annex Storage"].qty, 2)
		self.assertEqual(so_annex["_Test Annex Storage"].rate, 30)

		# Subscription plans must include the annex items (regression guard:
		# ERPNext drops non-recurring SO lines from the Subscription)
		self.assertTrue(sales_order.subscription)
		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		plan_items = {p.item for p in subscription.plans}
		self.assertIn("_Test Annex Parking", plan_items)
		self.assertIn("_Test Annex Storage", plan_items)

	def test_amendment_cancels_non_fixed_duration_subscription(self):
		"""
		Amending a non-fixed-duration contract (e.g. to change its additional
		recurring items) must terminate the original subscription even though
		it has no cancellation_date. Otherwise the customer keeps being billed
		on both the original and the amendment's subscription.

		Mirror of the termination-path fix (commit ca4505d, issue #100): the
		amendment path filtered subscriptions on `cancellation_date > start`,
		which silently excludes the NULL cancellation_date of open-ended
		subscriptions.
		"""
		contract, original_subscription, amendment_start = self._amend_open_ended_contract()

		# The original subscription must now be cancelled the day before the amendment starts.
		original_subscription.reload()
		self.assertEqual(
			getdate(original_subscription.cancellation_date), getdate(add_days(amendment_start, -1))
		)

		# A new subscription carrying the amended items must exist alongside it.
		subscriptions = frappe.get_all(
			"Subscription", filters={"booking_contract": contract.name}, pluck="name"
		)
		self.assertEqual(len(subscriptions), 2)

	def test_additional_items_reject_non_recurring(self):
		"""Validation must refuse annex items that are not flagged as recurring."""
		one_off_code = "_Test Annex One Off"
		if not frappe.db.exists("Item", one_off_code):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": one_off_code,
					"item_name": one_off_code,
					"item_group": "All Item Groups",
					"is_stock_item": 0,
					"is_recurring_item": 0,
					"stock_uom": "Unit",
				}
			).insert(ignore_permissions=True)

		with self.assertRaises(frappe.ValidationError):
			self._create_contract_directly(
				contract_start_date=nowdate(),
				recurring_rate=100,
				additional_items=[{"item_code": one_off_code, "qty": 1, "rate": 10}],
			)

	def test_get_additional_item_rate_returns_price_list_rate(self):
		from bookings.bookings.doctype.booking_contract.booking_contract import get_additional_item_rate

		price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")
		frappe.get_doc(
			{
				"doctype": "Item Price",
				"item_code": "_Test Annex Parking",
				"price_list": price_list,
				"price_list_rate": 42,
			}
		).insert(ignore_if_duplicate=True)

		rate = get_additional_item_rate(
			item_code="_Test Annex Parking",
			customer="_Test Customer",
			company=erpnext.get_default_company(),
		)
		self.assertEqual(rate, 42)

	# --- Fixed-duration switch tests ---

	def test_open_ended_type_produces_contract_without_end_date(self):
		"""
		Full issue flow: a contract type first set as fixed-duration (12 months) and
		then switched to open-ended must produce contracts with NO end date. The stale
		duration left on the type used to silently give every new contract a 12-month
		expiry that only surfaced after submit.
		"""
		contract_type = frappe.get_doc(
			{
				"doctype": "Booking Contract Type",
				"contract_type": "Switchable Office Booking",
				"contract_template": "Lorem Ipsum {{ doc.name }}",
				"fixed_duration": 1,
				"contract_duration": 12,
				"recurring_billing_item": "_Test Booking Item",
				"billing_recurrence": "Monthly",
			}
		)
		contract_type.insert(ignore_if_duplicate=True)

		# User switches the type to open-ended ("durée indéterminée")
		contract_type.fixed_duration = 0
		contract_type.save()
		self.assertEqual(contract_type.contract_duration, 0)

		contract = self._create_contract_directly(
			contract_type=contract_type.name,
			fixed_duration=0,
			contract_start_date=nowdate(),
		)
		contract.submit()

		self.assertIsNone(contract.contract_end_date)

	def test_fixed_duration_type_still_derives_end_date(self):
		"""Positive control: a fixed-duration contract still gets its end date derived."""
		start = nowdate()
		contract = self._create_contract_directly(
			fixed_duration=1,
			contract_start_date=start,
		)
		self.assertEqual(getdate(contract.contract_end_date), getdate(add_days(add_months(start, 12), -1)))

	def test_occupancy_follows_signed_amendments_of_a_fixed_term_contract(self):
		"""Amendments copy the fixed end date of the contract they amend, so each office must
		be released when the next signed amendment moves the customer, and termination must
		not bring the released offices back."""
		office_a, office_b, office_c = (self._make_office() for _ in range(3))
		contract = self._create_contract_directly(
			contract_start_date=add_months(nowdate(), -2),
			recurring_rate=100,
			resources=[{"booking_resource": office_a}],
		)
		contract.submit()
		contract.validate_contract()
		first_move, second_move = add_days(nowdate(), 10), add_days(nowdate(), 20)
		self._sign_amendment(contract, first_move, office_b)
		self._sign_amendment(contract, second_move, office_c)

		expected = {
			office_a: (getdate(contract.contract_start_date), getdate(add_days(first_move, -1))),
			office_b: (getdate(first_move), getdate(add_days(second_move, -1))),
			office_c: (getdate(second_move), getdate(contract.contract_end_date)),
		}
		self.assertEqual(self._get_occupancy_periods(expected), expected)

		termination_date = add_days(nowdate(), 40)
		contract.reload()
		contract.terminate_contract(termination_date)

		expected[office_c] = (getdate(second_move), getdate(termination_date))
		self.assertEqual(self._get_occupancy_periods(expected), expected)

	def test_occupancy_continues_through_an_amendment_keeping_the_office(self):
		"""An amendment that keeps the office must not make it look free the day before it starts."""
		office = self._make_office()
		contract = self._create_contract_directly(
			contract_start_date=add_months(nowdate(), -2),
			recurring_rate=100,
			resources=[{"booking_resource": office}],
		)
		contract.submit()
		contract.validate_contract()
		amendment = self._sign_amendment(contract, add_days(nowdate(), 10), office)

		result = get_contract_occupancy_data(nowdate(), nowdate())

		holdings = [holding for holding in result["contracts"] if holding.resource == office]
		self.assertEqual(len(holdings), 1)
		self.assertEqual(holdings[0].name, amendment.name)
		self.assertEqual(holdings[0].end, getdate(contract.contract_end_date))

	def _make_office(self):
		return (
			frappe.get_doc(
				{
					"doctype": "Booking Resource",
					"label": f"_Test Occupancy Office {frappe.generate_hash(length=8)}",
					"item_group": frappe.db.get_value("Item Group", {"is_group": 0}),
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _sign_amendment(self, contract, amendment_start_date, office):
		"""Amend the contract the way the desk "Amend contract" button does, moving it to `office`."""
		amendment = frappe.copy_doc(contract, ignore_no_copy=False)
		amendment.amended_contract = contract.name
		amendment.amendment_start_date = amendment_start_date
		amendment.resources = []
		amendment.append("resources", {"booking_resource": office})
		amendment.insert(ignore_permissions=True)
		amendment.submit()
		amendment.validate_contract()
		return amendment

	def _get_occupancy_periods(self, offices):
		result = get_contract_occupancy_data(nowdate(), add_months(nowdate(), 12))
		return {
			holding.resource: (holding.start, holding.end)
			for holding in result["contracts"]
			if holding.resource in offices
		}


ADDRESS_RECORDS = [
	{
		"doctype": "Address",
		"address_type": "Billing",
		"address_line1": "Address line 1",
		"address_title": "_Test Billing Address Title",
		"city": "Paris",
		"country": "France",
		"links": [{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}],
	},
]

CONTACT_RECORDS = [
	{
		"doctype": "Contact",
		"first_name": "Jean",
		"last_name": "Dupond",
		"email_ids": [{"email_id": "jean@dupond.com", "is_primary": 1, "doctype": "Contact Email"}],
		"is_primary_contact": 1,
		"links": [{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}],
	}
]


def _clear_contract_type_credit_rules(contract_type):
	try:
		contract_type.reload()
		contract_type.booking_credit_rules = []
		contract_type.save()
	except frappe.DoesNotExistError:
		pass


def _set_legacy_column(doctype, name, column, value):
	table = frappe.qb.DocType(doctype)
	frappe.qb.update(table).set(getattr(table, column), value).where(table.name == name).run()


def _cancel_order(sales_order):
	# A cart order can carry a payment request, which blocks its cancellation
	for payment_request in frappe.get_all(
		"Payment Request", filters={"reference_name": sales_order.name, "docstatus": 1}, pluck="name"
	):
		frappe.get_doc("Payment Request", payment_request).cancel()
	sales_order.reload()
	sales_order.cancel()


def _set_contract_type_deposits(deposits):
	contract_type = frappe.get_doc("Booking Contract Type", "Monthly Office Booking")
	contract_type.set("deposits", deposits)
	contract_type.save()


def _ensure_non_fixed_duration_contract_type():
	# Must be created in the test, not in setUp: validate_subscription_creation picks
	# the first matching contract type, and this would shadow "Monthly Office Booking"
	frappe.get_doc(
		{
			"doctype": "Booking Contract Type",
			"contract_type": "Non-Fixed Duration Booking",
			"contract_template": "Lorem Ipsum {{ doc.name }}",
			"fixed_duration": 0,
			"minimum_duration": 3,
			"prior_notice": 1,
			"recurring_billing_item": "_Test Booking Item",
			"billing_recurrence": "Monthly",
		}
	).insert(ignore_if_duplicate=True)


def _ensure_receivable_account(company, currency):
	receivable = frappe.get_cached_value("Company", company, "default_receivable_account")
	if frappe.get_cached_value("Account", receivable, "account_currency") == currency:
		return receivable

	abbr = frappe.get_cached_value("Company", company, "abbr")
	account = f"_Test Booking Debtors {currency} - {abbr}"
	if not frappe.db.exists("Account", account):
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": f"_Test Booking Debtors {currency}",
				"company": company,
				"parent_account": frappe.get_cached_value("Account", receivable, "parent_account"),
				"account_type": "Receivable",
				"account_currency": currency,
			}
		).insert(ignore_permissions=True)
	return account


def _ensure_booking_credit_type(label):
	"""Create a Booking Credit Type if it doesn't exist, return its name."""
	if frappe.db.exists("Booking Credit Type", label):
		return label

	item_code = f"{label} Item"
	if not frappe.db.exists("Item", item_code):
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": item_code,
				"item_name": item_code,
				"item_group": "All Item Groups",
				"is_stock_item": 0,
				"stock_uom": "Unit",
			}
		).insert(ignore_permissions=True)

	frappe.get_doc(
		{
			"doctype": "Booking Credit Type",
			"label": label,
			"item": item_code,
			"uom": "Unit",
			"credits": 1,
		}
	).insert(ignore_permissions=True)
	return label


ITEM_RECORDS = [
	{
		"description": "_Test Booking Item",
		"doctype": "Item",
		"is_recurring_item": 1,
		"has_batch_no": 0,
		"has_serial_no": 0,
		"inspection_required": 0,
		"is_stock_item": 0,
		"is_sub_contracted_item": 0,
		"item_code": "_Test Booking Item",
		"item_group": "All Item Groups",
		"item_name": "_Test Booking Item",
		"stock_uom": "Unit",
		"item_defaults": [],
		"recurrence_periods": [
			{"recurrence_period": "Daily"},
			{"recurrence_period": "Monthly"},
		],
	},
	{
		"description": "_Test Annex Parking",
		"doctype": "Item",
		"is_recurring_item": 1,
		"has_batch_no": 0,
		"has_serial_no": 0,
		"inspection_required": 0,
		"is_stock_item": 0,
		"is_sub_contracted_item": 0,
		"item_code": "_Test Annex Parking",
		"item_group": "All Item Groups",
		"item_name": "_Test Annex Parking",
		"stock_uom": "Unit",
		"item_defaults": [],
		"recurrence_periods": [{"recurrence_period": "Monthly"}],
	},
	{
		"description": "_Test Annex Storage",
		"doctype": "Item",
		"is_recurring_item": 1,
		"has_batch_no": 0,
		"has_serial_no": 0,
		"inspection_required": 0,
		"is_stock_item": 0,
		"is_sub_contracted_item": 0,
		"item_code": "_Test Annex Storage",
		"item_group": "All Item Groups",
		"item_name": "_Test Annex Storage",
		"stock_uom": "Unit",
		"item_defaults": [],
		"recurrence_periods": [{"recurrence_period": "Monthly"}],
	},
]
