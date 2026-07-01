# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from contextlib import contextmanager

import frappe
from frappe.utils.nestedset import get_root_of

from bookings.bookings.shopping_cart.cart import add_new_address, get_party
from bookings.tests.utils import BookingsTestSuite

TEST_USER = "cart_addr_671@example.com"


@contextmanager
def with_user(user):
	original_user = frappe.session.user if frappe.session else None
	frappe.set_user(user)
	yield
	frappe.set_user(original_user)


class TestCartAddressLinking(BookingsTestSuite):
	"""Regression test for GitLab #671.

	A brand-new portal user whose Contact is not linked to their Customer used to get
	"Billing Address does not belong to the {customer}" at checkout, because
	``add_new_address`` relied on ``Address.link_address()`` (owner-contact auto-link) and
	never linked the new address to the cart's party. See dokos/dokos#671.
	"""

	def setUp(self) -> None:
		super().setUp()  # call super first so per-test rollback works
		frappe.set_user("Administrator")

		# A Website User with a Contact that has a primary email but no Customer link.
		# This mirrors the production state where link_address() finds the Contact but
		# cannot supply the Customer link.
		if not frappe.db.exists("User", TEST_USER):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": TEST_USER,
					"first_name": "Cart",
					"last_name": "Address",
					"user_type": "Website User",
					"send_welcome_email": 0,
				}
			).insert(ignore_permissions=True)

		self.customer = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": "Test Customer 671",
				"customer_type": "Individual",
				"customer_group": "_Test Customer Group",
				"territory": get_root_of("Territory"),
			}
		)
		self.customer.append("portal_users", {"user": TEST_USER})
		self.customer.flags.ignore_mandatory = True
		self.customer.insert(ignore_permissions=True)

		# Contact for the user, deliberately NOT linked to the Customer.
		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "Cart",
				"last_name": "Address",
				"email_ids": [{"email_id": TEST_USER, "is_primary": 1}],
			}
		)
		contact.flags.ignore_mandatory = True
		contact.insert(ignore_permissions=True)

	def test_new_address_is_linked_to_cart_party(self):
		with with_user(TEST_USER):
			# Sanity: get_party resolves to our Customer via the Portal User, without
			# linking the Contact to it (the reproduction precondition).
			party = get_party()
			self.assertEqual(party.doctype, "Customer")
			self.assertEqual(party.name, self.customer.name)

			address = add_new_address(
				frappe.as_json(
					{
						"address_title": "Cart Address 671",
						"address_type": "Billing",
						"address_line1": "205 avenue de la Gare",
						"city": "Valence",
						"country": "France",
					}
				)
			)

		# The address must belong to the cart Customer via a Dynamic Link — exactly what
		# ERPNext's PartyValidator checks before accepting the quotation.
		self.assertTrue(
			frappe.db.exists(
				"Dynamic Link",
				{
					"parent": address.name,
					"parenttype": "Address",
					"link_doctype": "Customer",
					"link_name": self.customer.name,
				},
			),
			"New cart address was not linked to the customer",
		)
