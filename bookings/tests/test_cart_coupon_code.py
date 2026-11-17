# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from bookings.bookings.doctype.booking_credit.test_booking_credit import (
	CUSTOMER,
	ITEM,
	_make_test_fixtures,
)
from bookings.bookings.shopping_cart import cart
from bookings.tests.utils import BookingsTestSuite
from bookings.ui.utils import ui_get_cart

TEST_USER = "cart_coupon@example.com"
COUPON = "_Test Coupon 10"
COMPANY = "Mappemonde"
PRICE_LIST = "Standard Selling"
RATE = 100.0
DISCOUNT = 10
COUPON_FIELD_SHOWN = frappe._dict(show_apply_coupon_code_in_website=1)
COUPON_FIELD_HIDDEN = frappe._dict(show_apply_coupon_code_in_website=0)


@contextmanager
def with_user(user):
	original_user = frappe.session.user if frappe.session else None
	frappe.set_user(user)
	try:
		yield
	finally:
		frappe.set_user(original_user)


class TestCartCouponCode(UnitTestCase):
	"""A gift card belongs to one customer, so the cart checks it against the cart's customer."""

	def apply_coupon(self, quotation_to, party_name, cart_settings=COUPON_FIELD_SHOWN):
		quotation = frappe._dict(quotation_to=quotation_to, party_name=party_name, flags=frappe._dict())
		quotation.save = lambda: None
		with (
			patch.object(cart, "get_shopping_cart_settings", return_value=cart_settings),
			patch.object(cart, "_get_cart_quotation", return_value=quotation),
			patch.object(frappe, "get_all", return_value=[frappe._dict(name="GIFT-1")]),
			patch("erpnext.accounts.doctype.pricing_rule.utils.validate_coupon_code") as validate,
		):
			cart.apply_coupon_code("GIFT1", None)
		return validate

	def test_passes_the_cart_customer(self):
		self.apply_coupon("Customer", "_Test Customer").assert_called_once_with("GIFT-1", "_Test Customer")

	def test_no_customer_for_a_lead_cart(self):
		self.apply_coupon("Lead", "_Test Lead").assert_called_once_with("GIFT-1", None)

	def test_refused_unless_the_coupon_field_is_shown(self):
		# Hiding the field is not enough: the endpoint is whitelisted and callable directly.
		with self.assertRaisesRegex(frappe.ValidationError, "not enabled"):
			self.apply_coupon("Customer", "_Test Customer", cart_settings=COUPON_FIELD_HIDDEN)


class TestCartCouponDiscount(BookingsTestSuite):
	"""The portal cart's promo-code field applies and removes a coupon.

	Removing one used to leave its discount behind: erpnext zeroes
	``additional_discount_percentage`` when no coupon is set, but recomputes
	``discount_amount`` only from a non-zero percentage, so the amount stuck and the
	customer kept a discount they had just given up.
	"""

	def setUp(self) -> None:
		super().setUp()
		frappe.set_user("Administrator")
		_make_test_fixtures()

		frappe.db.set_single_value(
			"Booking Settings",
			{
				"cart_enabled": 1,
				"cart_company": COMPANY,
				"cart_price_list": PRICE_LIST,
				"cart_show_coupon_code": 1,
			},
		)
		frappe.clear_cache(doctype="Booking Settings")

		self._make_portal_user()
		self._make_item_price()
		self.coupon = self._make_coupon()
		self.quotation = self._make_cart_quotation()

	def _make_portal_user(self):
		if not frappe.db.exists("User", TEST_USER):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": TEST_USER,
					"first_name": "Cart",
					"last_name": "Coupon",
					"user_type": "Website User",
					"send_welcome_email": 0,
				}
			).insert(ignore_permissions=True)

		customer = frappe.get_doc("Customer", CUSTOMER)
		if TEST_USER not in [row.user for row in customer.portal_users]:
			customer.append("portal_users", {"user": TEST_USER})
			customer.flags.ignore_mandatory = True
			customer.save(ignore_permissions=True)

	def _make_item_price(self):
		if frappe.db.exists("Item Price", {"item_code": ITEM, "price_list": PRICE_LIST}):
			return
		frappe.get_doc(
			{
				"doctype": "Item Price",
				"item_code": ITEM,
				"price_list": PRICE_LIST,
				"price_list_rate": RATE,
			}
		).insert(ignore_permissions=True)

	def _make_coupon(self):
		"""A transaction-level percentage rule — the shape that leaves a stale amount."""
		rule = frappe.db.get_value("Pricing Rule", {"title": COUPON})
		if not rule:
			rule = (
				frappe.get_doc(
					{
						"doctype": "Pricing Rule",
						"title": COUPON,
						"apply_on": "Transaction",
						"price_or_product_discount": "Price",
						"selling": 1,
						"coupon_code_based": 1,
						"company": COMPANY,
						"currency": frappe.get_cached_value("Company", COMPANY, "default_currency"),
						"rate_or_discount": "Discount Percentage",
						"discount_percentage": DISCOUNT,
						"valid_from": frappe.utils.add_days(frappe.utils.nowdate(), -1),
					}
				)
				.insert(ignore_permissions=True)
				.name
			)

		if not frappe.db.exists("Coupon Code", COUPON):
			frappe.get_doc(
				{
					"doctype": "Coupon Code",
					"coupon_name": COUPON,
					"coupon_code": COUPON,
					"coupon_type": "Promotional",
					"pricing_rule": rule,
					"valid_from": frappe.utils.add_days(frappe.utils.nowdate(), -1),
				}
			).insert(ignore_permissions=True)

		return COUPON

	def _make_cart_quotation(self):
		# contact_email and company are how _get_cart_quotation() finds the customer's cart.
		quotation = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": CUSTOMER,
				"company": COMPANY,
				"order_type": "Shopping Cart",
				"selling_price_list": PRICE_LIST,
				"contact_email": TEST_USER,
				"transaction_date": frappe.utils.nowdate(),
				"items": [{"item_code": ITEM, "qty": 1, "uom": "Unit", "rate": RATE}],
			}
		)
		quotation.flags.ignore_permissions = True
		return quotation.insert(ignore_permissions=True)

	def test_coupon_discounts_the_cart_and_removing_it_restores_the_price(self):
		self.assertEqual(self.quotation.grand_total, RATE)

		with with_user(TEST_USER):
			applied = cart.apply_coupon_code(self.coupon, "")
			self.assertEqual(applied.coupon_code, self.coupon)
			self.assertEqual(applied.grand_total, RATE * (100 - DISCOUNT) / 100)

			removed = cart.remove_coupon_code()

		self.assertFalse(removed.coupon_code)
		self.assertEqual(removed.discount_amount, 0)
		self.assertEqual(removed.grand_total, RATE)

	def test_the_cart_shows_the_code_the_customer_typed(self):
		"""The Coupon Code document is named after its coupon_name, not its coupon_code."""
		code = "PORTAL10"
		frappe.db.set_value("Coupon Code", self.coupon, "coupon_code", code)
		self.addCleanup(frappe.db.set_value, "Coupon Code", self.coupon, "coupon_code", COUPON)
		frappe.db.set_value("Quotation", self.quotation.name, "coupon_code", self.coupon)

		with with_user(TEST_USER):
			payload = ui_get_cart()

		assert payload, "the portal user has a cart"
		self.assertEqual(payload["coupon_code"], self.coupon)
		self.assertEqual(payload["applied_coupon_code"], code)
