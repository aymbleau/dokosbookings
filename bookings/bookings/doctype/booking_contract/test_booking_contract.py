# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from frappe.tests import IntegrationTestCase
from frappe.tests.utils import make_test_objects
from frappe.utils import add_days, add_months, getdate, nowdate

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

	def test_contract_creation_from_sales_order(self):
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
		"""Terminating a non-fixed-duration contract should cancel linked subscriptions."""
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
		contract = frappe.get_doc("Booking Contract", sales_order.booking_contract)
		subscription = frappe.get_doc("Subscription", sales_order.subscription)

		# Non-fixed-duration subscriptions have no cancellation_date
		self.assertIsNone(subscription.cancellation_date)

		termination_date = add_days(nowdate(), 30)
		contract.terminate_contract(termination_date)

		subscription.reload()
		self.assertEqual(getdate(subscription.cancellation_date), getdate(termination_date))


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
