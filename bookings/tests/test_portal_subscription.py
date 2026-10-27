# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.utils import add_days, today

from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.list import get_list
from bookings.ui.api_handlers.subscription import cancel_subscription


class TestPortalSubscription(BookingsTestSuite):
	CUSTOMER = "_Test Portal Subscription Customer"
	USER = "portal-subscriber@example.com"

	def setUp(self):
		super().setUp()
		if not frappe.db.exists("User", self.USER):
			user = frappe.new_doc("User")
			user.email = self.USER
			user.first_name = "Portal Subscriber"
			user.user_type = "Website User"
			user.send_welcome_email = False
			user.append("roles", {"role": "Customer"})
			user.insert(ignore_permissions=True)

		if not frappe.db.exists("Customer", self.CUSTOMER):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": self.CUSTOMER,
					"customer_group": frappe.db.get_single_value("Selling Settings", "customer_group"),
					"territory": frappe.db.get_single_value("Selling Settings", "territory"),
					"portal_users": [{"user": self.USER}],
				}
			).insert(ignore_permissions=True)

		self.customer_doc = frappe.get_doc("Customer", self.CUSTOMER)
		self._grant_read_all_invoices()
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)

	def _grant_read_all_invoices(self):
		# Org rights are fail-closed: the member needs an explicit permission doc.
		filters = {"user": self.USER, "reference_doctype": "Customer", "reference_name": self.CUSTOMER}
		if not frappe.db.exists("Bookings Portal Permission", filters):
			frappe.new_doc("Bookings Portal Permission", **filters).insert(ignore_permissions=True)
		frappe.db.set_value("Bookings Portal Permission", filters, "p_read_all_invoices", 1)

	def _make_subscription(self, customer=None):
		subscription = frappe.new_doc("Subscription")
		subscription.customer = customer or self.CUSTOMER
		subscription.company = "_Test Company"
		subscription.currency = "INR"
		subscription.start = today()
		subscription.recurrence_period = "Monthly"
		subscription.append(
			"plans",
			{
				"item": "_Test Non Stock Item",
				"qty": 1,
				"uom": "Unit",
				"fixed_rate": 150,
				"description": "Test Item",
				"price_determination": "Fixed rate",
			},
		)
		subscription.insert(ignore_permissions=True)
		subscription.process()
		subscription.reload()
		return subscription

	@contextmanager
	def _as_portal_user(self):
		frappe.set_user(self.USER)
		with (
			patch("bookings.ui.api_handlers.list.ui_get_party", return_value=self.customer_doc),
			patch("bookings.ui.api_handlers.members.ui_get_party", return_value=self.customer_doc),
		):
			yield

	@BookingsTestSuite.change_settings("Booking Settings", {"allow_subscription_cancellation": 1})
	def test_customer_cancels_at_end_of_current_period(self):
		subscription = self._make_subscription()
		self.assertTrue(subscription.current_invoice_end)

		with self._as_portal_user():
			listed = get_list("Subscription")
			self.assertEqual([row["name"] for row in listed], [subscription.name])
			self.assertEqual(listed[0]["title"], "_Test Non Stock Item")

			cancel_subscription(subscription.name)

		subscription.reload()
		self.assertEqual(subscription.cancellation_date, subscription.current_invoice_end)
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{
					"reference_doctype": "Subscription",
					"reference_name": subscription.name,
					"comment_type": "Info",
				},
			)
		)

	@BookingsTestSuite.change_settings("Booking Settings", {"allow_subscription_cancellation": 0})
	def test_cancellation_refused_when_disabled(self):
		subscription = self._make_subscription()

		with self._as_portal_user():
			self.assertRaises(frappe.PermissionError, cancel_subscription, subscription.name)

		self.assertFalse(frappe.db.get_value("Subscription", subscription.name, "cancellation_date"))

	@BookingsTestSuite.change_settings("Booking Settings", {"allow_subscription_cancellation": 1})
	def test_another_customers_subscription_cannot_be_cancelled(self):
		subscription = self._make_subscription(customer="_Test Customer")

		with self._as_portal_user():
			self.assertRaises(frappe.DoesNotExistError, cancel_subscription, subscription.name)

		self.assertFalse(frappe.db.get_value("Subscription", subscription.name, "cancellation_date"))

	@BookingsTestSuite.change_settings("Booking Settings", {"allow_subscription_cancellation": 1})
	def test_lapsed_period_is_not_backdated(self):
		subscription = self._make_subscription()
		frappe.db.set_value("Subscription", subscription.name, "current_invoice_end", add_days(today(), -1))

		with self._as_portal_user():
			self.assertRaises(frappe.ValidationError, cancel_subscription, subscription.name)

		self.assertFalse(frappe.db.get_value("Subscription", subscription.name, "cancellation_date"))

	@BookingsTestSuite.change_settings("Booking Settings", {"allow_subscription_cancellation": 1})
	def test_contract_subscription_goes_through_its_contract(self):
		subscription = self._make_subscription()
		frappe.db.set_value("Subscription", subscription.name, "booking_contract", "_Test Contract")

		with self._as_portal_user():
			self.assertEqual(get_list("Subscription"), [])
			self.assertRaises(frappe.DoesNotExistError, cancel_subscription, subscription.name)
