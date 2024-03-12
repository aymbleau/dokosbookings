# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.test_runner import make_test_objects
from frappe.utils import add_days, nowdate, add_months

from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order

class TestBookingContract(FrappeTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		item = frappe.get_doc("Item", "_Test Non Stock Item")
		item.is_recurring_item = True

		for period in ["Daily", "Monthly"]:
			item.append("recurrence_periods", {"recurrence_period": period})
		item.save()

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
				"recurring_billing_item": item.name,
				"billing_recurrence": "Monthly",
			}
		)

		contract_type.insert(ignore_if_duplicate=True)

	def test_contract_creation_from_sales_order(self):
		sales_order = make_sales_order(do_not_save=True)
		sales_order.recurrence_period = "Monthly"
		sales_order.delivery_date = add_days(nowdate(), 10)
		sales_order.append(
			"items",
			{
				"item_code": "_Test Non Stock Item",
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
		self.assertEqual(subscription.start, sales_order.transaction_date)
		self.assertEqual(subscription.cancellation_date, add_days(add_months(subscription.start, 12), -1))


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
		"email_ids": [
			{
				"email_id": "jean@dupond.com",
				"is_primary": 1,
				"doctype": "Contact Email"
			}
		],
		"is_primary_contact": 1,
		"links": [
			{"link_doctype": "Customer", "link_name": "_Test Customer", "doctype": "Dynamic Link"}
		],
	}
]