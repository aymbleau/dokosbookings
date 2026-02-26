# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from frappe.tests import IntegrationTestCase
from frappe.tests.utils import make_test_objects
from frappe.utils import add_days, add_months, getdate, nowdate

from bookings.bookings.doctype.booking_contract.booking_contract import update_contracts_status

test_dependencies = ["Item", "Customer"]


class TestBookingContract(IntegrationTestCase):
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

	def _create_booking_sales_order(self):
		"""Create and submit a sales order with a recurring booking item."""
		sales_order = make_sales_order(do_not_save=True)
		sales_order.recurrence_period = "Monthly"
		sales_order.delivery_date = add_days(nowdate(), 10)
		sales_order.append(
			"items",
			{
				"item_code": "_Test Booking Item",
				"qty": 1,
				"uom": "Unit",
				"description": "Test Item",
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
			"company": frappe.defaults.get_defaults().company,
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

	def test_contract_creation_from_sales_order(self):
		sales_order = self._create_booking_sales_order()

		self.assertTrue(sales_order.subscription)
		self.assertTrue(sales_order.booking_contract)

		subscription = frappe.get_doc("Subscription", sales_order.subscription)
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		self.assertEqual(subscription.start, contract.contract_start_date)
		self.assertEqual(subscription.start, sales_order.from_date)
		self.assertEqual(
			subscription.cancellation_date, add_days(add_months(subscription.start, 12), -1)
		)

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
		self.assertEqual(
			getdate(subscription.cancellation_date), getdate(add_days(nowdate(), 15))
		)

	def test_non_fixed_duration_contract_termination(self):
		"""
		Issue #100: Terminating a non-fixed-duration contract should cancel
		linked subscriptions even when subscription.cancellation_date is None.
		"""
		# Must be created here, not in setUp: validate_subscription_creation picks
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

	# --- Minimum termination date tests ---

	def test_min_termination_date_within_minimum_duration(self):
		start = add_months(nowdate(), -3)
		contract = self._create_contract_directly(
			contract_start_date=start,
			contract_end_date=None,
			fixed_duration=0,
		)

		min_date = contract.get_minimum_termination_date()
		# minimum_duration=6, so min date >= start + 6 months
		self.assertGreaterEqual(getdate(min_date), getdate(add_months(start, 6)))

	def test_min_termination_date_notice_applies_after_minimum(self):
		start = add_months(nowdate(), -7)
		contract = self._create_contract_directly(
			contract_start_date=start,
			contract_end_date=None,
			fixed_duration=0,
		)

		min_date = contract.get_minimum_termination_date()
		# We're past minimum_duration (7 > 6), so prior_notice (1 month) applies from today
		self.assertGreaterEqual(getdate(min_date), getdate(add_months(nowdate(), 1)))


ADDRESS_RECORDS = [
	{
		"doctype": "Address",
		"address_type": "Billing",
		"address_line1": "Address line 1",
		"address_title": "_Test Billing Address Title",
		"city": "Paris",
		"country": "France",
		"links": [
			{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}
		],
	},
]

CONTACT_RECORDS = [
	{
		"doctype": "Contact",
		"first_name": "Jean",
		"last_name": "Dupond",
		"email_ids": [{"email_id": "jean@dupond.com", "is_primary": 1, "doctype": "Contact Email"}],
		"is_primary_contact": 1,
		"links": [
			{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}
		],
	}
]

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
]
