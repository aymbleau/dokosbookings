# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from contextlib import contextmanager
from unittest.mock import patch

import frappe

from bookings.bookings.doctype.bookings_portal_permission.bookings_portal_permission import (
	PERMISSION_FIELDS,
)
from bookings.tests.utils import BookingsTestSuite


class TestOrgPermission(BookingsTestSuite):
	"""Org rights are fail-closed (dokos/bookings#180).

	A portal user without a Bookings Portal Permission doc has no org rights, and a
	contact link to a customer never makes the user one of its portal users.
	"""

	CUSTOMER = "_Test Org Perm Customer"
	FOREIGN_CUSTOMER = "_Test Org Perm Foreign Customer"
	MANAGER = "org-perm-manager@example.com"
	MEMBER = "org-perm-member@example.com"
	INVITED = "org-perm-invited@example.com"

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		for email in (self.MANAGER, self.MEMBER):
			self._make_user(email)
		self.customer = self._make_customer(self.CUSTOMER, [self.MANAGER, self.MEMBER])
		self._make_customer(self.FOREIGN_CUSTOMER, [])

	def test_member_without_permission_doc_has_no_org_permission(self):
		with self._as_member(self.MEMBER):
			for fieldname in PERMISSION_FIELDS:
				self.assertFalse(self._has_permission(fieldname), fieldname)

	def test_member_with_permission_doc_has_only_its_flags(self):
		self._make_permission(self.MEMBER, p_read_all_invoices=1)

		with self._as_member(self.MEMBER):
			self.assertTrue(self._has_permission("p_read_all_invoices"))
			self.assertFalse(self._has_permission("p_manage_members"))
			self.assertFalse(self._has_permission("p_cancel_org_bookings"))
			self.assertFalse(self._has_permission("p_resources_bookings_allowed"))

	def test_member_without_permission_doc_cannot_manage_members(self):
		from bookings.ui.api_handlers.members import list_org_members

		with self._as_member(self.MEMBER):
			self.assertRaises(frappe.ValidationError, list_org_members)

	def test_patch_creates_full_rights_for_existing_members(self):
		from bookings.patches.create_missing_portal_permissions import execute

		self._make_permission(self.MANAGER, p_manage_members=1)

		execute()
		execute()

		member_docs = self._get_permissions(self.MEMBER)
		self.assertEqual(len(member_docs), 1)
		self.assertTrue(all(member_docs[0][f] for f in PERMISSION_FIELDS))
		# An explicit doc is never touched.
		manager_docs = self._get_permissions(self.MANAGER)
		self.assertEqual(len(manager_docs), 1)
		self.assertFalse(manager_docs[0]["p_read_all_invoices"])

	def test_invitation_creates_permission_doc_with_chosen_rights(self):
		from bookings.ui.api_handlers.members import upsert_org_members

		self._make_permission(self.MANAGER, p_manage_members=1)
		self._make_user(self.INVITED)
		chosen = {fieldname: False for fieldname in PERMISSION_FIELDS}
		chosen["p_resources_bookings_allowed"] = True

		with self._as_member(self.MANAGER):
			upsert_org_members({self.INVITED: {"ADDED": True, **chosen}})

		docs = self._get_permissions(self.INVITED)
		self.assertEqual(len(docs), 1)
		for fieldname, value in chosen.items():
			self.assertEqual(bool(docs[0][fieldname]), value, fieldname)
		self.assertTrue(self._is_portal_user(self.CUSTOMER, self.INVITED))

	def test_invitation_without_rights_is_explicit_owner(self):
		from bookings.ui.api_handlers.members import upsert_org_members

		self._make_permission(self.MANAGER, p_manage_members=1)
		self._make_user(self.INVITED)

		with self._as_member(self.MANAGER):
			upsert_org_members({self.INVITED: {"ADDED": True}})

		docs = self._get_permissions(self.INVITED)
		self.assertEqual(len(docs), 1)
		self.assertTrue(all(docs[0][f] for f in PERMISSION_FIELDS))

	def test_member_without_doc_can_be_removed(self):
		from bookings.ui.api_handlers.members import upsert_org_members

		self._make_permission(self.MANAGER, p_manage_members=1)

		with self._as_member(self.MANAGER):
			upsert_org_members({self.MEMBER: {"REMOVED": True}})

		self.assertFalse(self._is_portal_user(self.CUSTOMER, self.MEMBER))

	def test_contact_link_to_foreign_customer_does_not_enrol(self):
		from bookings.bookings.shopping_cart import cart

		user = "org-perm-foreign-link@example.com"
		self._make_user(user)
		self._make_contact(user, [self.FOREIGN_CUSTOMER])

		frappe.set_user(user)
		with self._cart_settings(enabled=0), self.assertRaises(frappe.Redirect):
			cart.get_party()
		frappe.local.flags.redirect_location = None

		self.assertFalse(self._is_portal_user(self.FOREIGN_CUSTOMER, user))

	def test_contact_link_to_foreign_customer_gives_own_customer(self):
		from bookings.bookings.shopping_cart import cart

		user = "org-perm-own-customer@example.com"
		self._make_user(user)
		self._make_contact(user, [self.FOREIGN_CUSTOMER])

		frappe.set_user(user)
		with self._cart_settings(enabled=1):
			party = cart.get_party()

		self.assertNotEqual(party.name, self.FOREIGN_CUSTOMER)
		self.assertFalse(self._is_portal_user(self.FOREIGN_CUSTOMER, user))
		self.assertTrue(self._is_portal_user(party.name, user))
		docs = self._get_permissions(user, party.name)
		self.assertEqual(len(docs), 1)
		self.assertTrue(all(docs[0][f] for f in PERMISSION_FIELDS))

	def test_portal_user_resolves_to_their_customer(self):
		from bookings.bookings.shopping_cart import cart

		self._make_contact(self.MEMBER, [self.FOREIGN_CUSTOMER, self.CUSTOMER])

		frappe.set_user(self.MEMBER)
		with self._cart_settings(enabled=1):
			party = cart.get_party()

		self.assertEqual(party.name, self.CUSTOMER)
		self.assertFalse(self._is_portal_user(self.FOREIGN_CUSTOMER, self.MEMBER))

	def test_new_customer_gives_owner_rights_to_its_portal_users(self):
		name = "_Test Org Perm New Customer"
		if frappe.db.exists("Customer", name):
			frappe.delete_doc("Customer", name, ignore_permissions=True, force=True)
		customer = frappe.new_doc("Customer")
		customer.update(
			{
				"customer_name": name,
				"customer_group": self._customer_group(),
				"territory": frappe.db.get_value("Territory", {"is_group": 0}),
			}
		)
		customer.append("portal_users", {"user": self.MEMBER})
		customer.insert(ignore_permissions=True)

		permissions = self._get_permissions(self.MEMBER, customer.name)
		self.assertEqual(len(permissions), 1)
		for fieldname in PERMISSION_FIELDS:
			self.assertTrue(permissions[0].get(fieldname), fieldname)

	@contextmanager
	def _as_member(self, user):
		frappe.set_user(user)
		with patch("bookings.ui.api_handlers.members.ui_get_party", return_value=self.customer):
			yield
		frappe.set_user("Administrator")

	@contextmanager
	def _cart_settings(self, enabled):
		settings = frappe._dict(enabled=enabled, default_customer_group=self._customer_group())
		with patch("bookings.bookings.shopping_cart.cart.get_shopping_cart_settings", return_value=settings):
			yield

	def _has_permission(self, fieldname):
		from bookings.ui.api_handlers.members import bookings_has_org_permission

		return bookings_has_org_permission(fieldname)

	def _make_permission(self, user, **flags):
		doc = frappe.new_doc("Bookings Portal Permission")
		doc.update({"user": user, "reference_doctype": "Customer", "reference_name": self.CUSTOMER})
		for fieldname in PERMISSION_FIELDS:
			doc.set(fieldname, flags.get(fieldname, 0))
		doc.insert(ignore_permissions=True)
		return doc

	def _get_permissions(self, user, customer=None):
		return frappe.get_all(
			"Bookings Portal Permission",
			filters={
				"user": user,
				"reference_doctype": "Customer",
				"reference_name": customer or self.CUSTOMER,
			},
			fields=list(PERMISSION_FIELDS),
		)

	def _is_portal_user(self, customer, user):
		return bool(
			frappe.db.exists("Portal User", {"parent": customer, "parenttype": "Customer", "user": user})
		)

	def _make_user(self, email):
		if frappe.db.exists("User", email):
			return
		user = frappe.new_doc("User")
		user.update({"email": email, "first_name": email.split("@")[0], "user_type": "Website User"})
		user.send_welcome_email = False
		user.append("roles", {"role": "Customer"})
		user.insert(ignore_permissions=True)

	def _make_customer(self, name, users):
		if frappe.db.exists("Customer", name):
			frappe.delete_doc("Customer", name, ignore_permissions=True, force=True)
		customer = frappe.new_doc("Customer")
		customer.update(
			{
				"customer_name": name,
				"customer_group": self._customer_group(),
				"territory": frappe.db.get_value("Territory", {"is_group": 0}),
			}
		)
		customer.insert(ignore_permissions=True)
		# Legacy rows: portal users added before permission docs were required.
		for idx, user in enumerate(users, start=1):
			row = frappe.new_doc("Portal User")
			row.update(
				{
					"parent": name,
					"parenttype": "Customer",
					"parentfield": "portal_users",
					"idx": idx,
					"user": user,
				}
			)
			row.db_insert()
		return frappe.get_doc("Customer", customer.name)

	def _make_contact(self, user, customers):
		for name in frappe.get_all("Contact Email", {"email_id": user}, pluck="parent"):
			frappe.delete_doc("Contact", name, ignore_permissions=True, force=True)
		contact = frappe.new_doc("Contact")
		contact.first_name = user.split("@")[0]
		for customer in customers:
			contact.append("links", {"link_doctype": "Customer", "link_name": customer})
		contact.add_email(user, is_primary=True)
		contact.insert(ignore_permissions=True)
		return contact

	def _customer_group(self):
		return frappe.db.get_value("Customer Group", {"is_group": 0})
