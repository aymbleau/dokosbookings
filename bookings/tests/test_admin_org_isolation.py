# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe

from bookings.tests.utils import BookingsTestSuite


class TestAdminOrgIsolation(BookingsTestSuite):
	"""The Administrator account must never act as a booking organization (#185).

	Resolving the cart under the Administrator session used to mint a Customer named
	get_fullname("Administrator") and expose it to real users; a console/batch job resolving
	other users while a webshop_customer cookie was set then bound every member to it and
	misfiled their documents. get_party() now refuses Administrator and only consults the
	session's org switcher when it resolves the session user itself.
	"""

	USER = "admin-org-member@example.com"
	CUSTOMER = "_Test Admin Org Real"

	def setUp(self):
		super().setUp()
		if not frappe.db.exists("User", self.USER):
			user = frappe.new_doc("User")
			user.email = self.USER
			user.first_name = self.USER.split("@")[0]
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

	def test_get_party_ignores_administrator(self):
		from bookings.bookings.shopping_cart.cart import get_party

		# Never mint or resolve a "Administrator" Customer for the system account.
		self.assertIsNone(get_party("Administrator"))

	def test_org_switcher_ignored_when_resolving_another_user(self):
		import bookings.bookings.shopping_cart.cart as cart

		# Session is Administrator; get_party resolves a member server-side (the console/batch
		# Booking Credit path). The session's org switcher must not be consulted for that member,
		# otherwise a stray webshop_customer cookie hijacks every member's party.
		with patch.object(cart, "_handle_multi_customer", return_value=None) as switcher:
			cart.get_party(self.USER)
		switcher.assert_not_called()
