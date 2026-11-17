# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from bookings.bookings.shopping_cart import cart
from bookings.controllers.sales_order import BookingSalesOrder

CART_SETTINGS = frappe._dict(
	company="_Test Company", authorized_modes_of_payment=["Online"], no_payment_gateway=0
)
PAYMENT_REQUEST = "ACC-PRQ-TEST-0001"


class TestCartPaymentMethod(UnitTestCase):
	"""The customer picks how to pay in the cart.

	A payment request takes its gateway from the customer's default mode of payment only,
	so a customer without one used to land on their orders instead of a payment page.
	"""

	def make_order(self):
		return BookingSalesOrder({"doctype": "Sales Order", "name": "SAL-ORD-TEST", "grand_total": 30})

	def test_place_order_refuses_a_method_the_cart_does_not_take(self):
		quotation = MagicMock()
		with (
			patch.object(cart, "get_shopping_cart_settings", return_value=CART_SETTINGS),
			patch.object(cart, "_get_cart_quotation", return_value=quotation),
			patch.object(cart, "get_cart_modes_of_payment", return_value=[{"name": "Online"}]),
			self.assertRaisesRegex(frappe.ValidationError, "not an accepted payment method"),
		):
			cart.place_order(mode_of_payment="Cash")

		quotation.submit.assert_not_called()

	def test_the_cart_lists_its_own_methods_whatever_webshop_accepts(self):
		erpnext_modes = [
			frappe._dict(name="Online", title="Card", icon="Credit Card", payment_gateway="Gateway"),
			frappe._dict(name="Other gateway", title=None, icon=None, payment_gateway="Other"),
		]
		with (
			patch.object(cart, "get_shopping_cart_settings", return_value=CART_SETTINGS),
			patch(
				"erpnext.accounts.doctype.mode_of_payment.mode_of_payment.get_authorized_modes_of_payment",
				return_value=erpnext_modes,
			),
			# What the hook returns when webshop is installed and its settings list no method
			patch("payments.www.payments.index.get_modes_of_payment", return_value=[]),
		):
			modes = cart.get_cart_modes_of_payment("_Test Company")

		self.assertEqual(modes, [{"name": "Online", "title": "Card", "icon": "Credit Card"}])

	def test_the_chosen_method_is_bound_to_the_payment_request(self):
		with (
			patch.object(frappe.db, "exists", return_value=PAYMENT_REQUEST),
			patch.object(
				cart, "get_cart_payment_url", return_value="https://gateway.test/pay"
			) as get_payment_url,
		):
			url = self.make_order().get_redirect_url(CART_SETTINGS, mode_of_payment="Online")

		get_payment_url.assert_called_once_with(PAYMENT_REQUEST, "Online")
		self.assertEqual(url, "https://gateway.test/pay")

	def test_without_a_method_the_customer_picks_one_on_the_payment_page(self):
		with (
			patch.object(frappe.db, "exists", return_value=PAYMENT_REQUEST),
			patch.object(frappe.db, "get_value", return_value=(None, "KEY")),
		):
			url = self.make_order().get_redirect_url(CART_SETTINGS)

		self.assertTrue(url.endswith("/payments?link=KEY"), url)
