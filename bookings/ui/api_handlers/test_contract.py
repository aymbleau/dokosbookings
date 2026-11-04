# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from bookings.ui.api_handlers import contract


class TestSignContract(FrappeTestCase):
	def test_sign_contract_redirects_to_the_sales_order_payment(self):
		booking_contract = MagicMock(status="Pending Signature", amended_contract=None)
		booking_contract.name = "BC-0001"
		booking_contract.has_webform_permission.return_value = True
		sales_order = MagicMock()
		sales_order.run_method.return_value = "/payment"
		cart_settings = frappe._dict(name="Webshop Settings")

		with (
			patch.object(contract.frappe, "get_doc", return_value=booking_contract),
			patch.object(contract.frappe.db, "get_value", return_value="SO-0001"),
			patch.object(contract.frappe, "get_cached_doc", return_value=sales_order),
			patch.object(contract, "get_shopping_cart_settings", return_value=cart_settings),
		):
			result = contract.sign_contract("BC-0001")

		self.assertEqual(result, {"redirect": "/payment"})
		booking_contract.validate_contract.assert_called_once()
		sales_order.run_method.assert_called_once_with("get_redirect_url", cart_settings, payment_link=True)
