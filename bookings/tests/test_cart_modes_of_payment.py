# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe

from bookings.bookings.shopping_cart.cart import get_debtors_account
from bookings.bookings.shopping_cart.settings import get_cart_settings
from bookings.patches.copy_cart_modes_of_payment_from_webshop import execute as copy_modes_of_payment
from bookings.tests.utils import BookingsTestSuite


class TestCartModesOfPayment(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.modes = frappe.get_all("Mode of Payment", order_by="name asc", pluck="name", limit=2)
		if len(self.modes) < 2:
			self.skipTest("Two Modes of Payment are required")

		frappe.db.delete("Modes of Payment", {"parenttype": ("in", ("Booking Settings", "Webshop Settings"))})
		frappe.clear_document_cache("Booking Settings", "Booking Settings")

	def set_booking_modes(self, modes):
		settings = frappe.get_single("Booking Settings")
		settings.cart_authorized_modes_of_payment = []
		for mode in modes:
			settings.append("cart_authorized_modes_of_payment", {"mode_of_payment": mode})
		settings.flags.ignore_mandatory = True
		settings.save()

	def add_webshop_mode(self, mode, idx):
		frappe.get_doc(
			{
				"doctype": "Modes of Payment",
				"parent": "Webshop Settings",
				"parenttype": "Webshop Settings",
				"parentfield": "authorized_modes_of_payment",
				"idx": idx,
				"mode_of_payment": mode,
			}
		).db_insert()

	def booking_modes(self):
		return [
			row.mode_of_payment
			for row in frappe.get_single("Booking Settings").cart_authorized_modes_of_payment
		]

	def test_cart_settings_read_booking_settings_modes(self):
		self.set_booking_modes(self.modes)
		self.assertEqual(get_cart_settings().authorized_modes_of_payment, self.modes)

	def test_debtors_account_requires_a_mode_of_payment(self):
		self.set_booking_modes([])
		settings = get_cart_settings()
		settings.no_payment_gateway = 0
		self.assertRaises(frappe.ValidationError, get_debtors_account, settings)

	def test_patch_copies_webshop_modes(self):
		for idx, mode in enumerate(reversed(self.modes), start=1):
			self.add_webshop_mode(mode, idx)

		copy_modes_of_payment()
		copy_modes_of_payment()

		self.assertEqual(self.booking_modes(), list(reversed(self.modes)))

	def test_patch_keeps_existing_booking_modes(self):
		self.set_booking_modes(self.modes[:1])
		self.add_webshop_mode(self.modes[1], 1)

		copy_modes_of_payment()

		self.assertEqual(self.booking_modes(), self.modes[:1])
