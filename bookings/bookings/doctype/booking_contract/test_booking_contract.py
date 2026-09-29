# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import erpnext
import frappe
from erpnext.accounts.doctype.subscription.subscription_state_manager import SubscriptionPeriod
from erpnext.accounts.doctype.subscription.test_subscription import create_subscription
from erpnext.selling.doctype.quotation.mapper import _make_sales_order
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from frappe.tests.utils import make_test_objects
from frappe.utils import add_days, add_months, date_diff, getdate, nowdate

from bookings.bookings.api.widgets import get_contract_occupancy_data
from bookings.bookings.doctype.booking_contract.booking_contract import update_contracts_status
from bookings.bookings.doctype.booking_credit.booking_credit import (
	automatic_booking_credit_allocation,
)
from bookings.bookings.web_form.booking_contract.booking_contract import terminate_contract
from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.contract import get_minimum_termination_date

test_dependencies = ["Item", "Customer"]


class TestBookingContract(BookingsTestSuite):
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

		super().setUp()

	def _create_booking_sales_order(self, rate=None, delivery_date=None):
		"""Create and submit a sales order with a recurring booking item."""
		sales_order = make_sales_order(do_not_save=True)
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

		# Create a contract with a deposit
		contract = self._create_contract_directly(
			contract_start_date=START,
			recurring_rate=100,
			deposit=500,
			one_time_fees=200,
		)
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

		# The deposit and one_time_fees should NOT have been copied
		self.assertFalse(amendment.deposit)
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

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": 0})
	def test_portal_order_contract_holds_the_charged_deposit(self):
		"""The cart charges the contract type's deposit on the order: the contract it creates
		must hold that deposit as a Booking Deposit linked to the order, as the desk flow does,
		or it can never be refunded."""
		company = erpnext.get_default_company()
		deposit_account = frappe.db.get_value(
			"Account",
			{"company": company, "root_type": "Liability", "is_group": 0, "account_type": ["is", "not set"]},
		)
		self.assertTrue(deposit_account, f"{company} has no untyped liability account to hold deposits")
		frappe.db.set_value("Company", company, "booking_deposit_account", deposit_account)
		frappe.db.set_value("Booking Contract Type", "Monthly Office Booking", "deposit", 500)

		quotation = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": "_Test Customer",
				"company": company,
				"order_type": "Shopping Cart",
				"recurrence_period": "Monthly",
				"items": [{"item_code": "_Test Booking Item", "qty": 1, "rate": 100}],
			}
		)
		quotation.insert(ignore_permissions=True)
		quotation.submit()

		sales_order = frappe.get_doc(_make_sales_order(quotation.name, ignore_permissions=True))
		sales_order.delivery_date = add_days(nowdate(), 10)
		sales_order.insert(ignore_permissions=True)
		sales_order.submit()
		sales_order.reload()

		deposits = frappe.get_all(
			"Booking Deposit",
			filters={"booking_contract": sales_order.booking_contract, "docstatus": 1},
			fields=["name", "amount"],
		)
		self.assertEqual(len(deposits), 1)
		self.assertEqual(deposits[0].amount, 500)
		self.assertEqual(sales_order.booking_deposit, deposits[0].name)
		self.assertEqual(
			frappe.db.get_value("Booking Contract", sales_order.booking_contract, "deposit"), 500
		)

		deposit_rows = [tax for tax in sales_order.taxes if tax.account_head == deposit_account]
		self.assertEqual([tax.tax_amount for tax in deposit_rows], [500])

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
