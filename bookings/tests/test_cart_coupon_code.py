# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from bookings.bookings.shopping_cart import cart


class TestCartCouponCode(UnitTestCase):
	"""A gift card belongs to one customer, so the cart checks it against the cart's customer."""

	def apply_coupon(self, quotation_to, party_name):
		quotation = frappe._dict(quotation_to=quotation_to, party_name=party_name, flags=frappe._dict())
		quotation.save = lambda: None
		with (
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
