# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe

from bookings.controllers.contact import get_documents_with_outdated_email, update_contact_email
from bookings.tests.utils import BookingsTestSuite


class TestContactEmailPropagation(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		self.contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": f"Email Change {frappe.generate_hash(length=6)}",
				"email_ids": [{"email_id": "former@example.com", "is_primary": 1}],
			}
		).insert(ignore_permissions=True)

	def _contract(self, status, docstatus=1, email="former@example.com"):
		# Inserted raw: the propagation reads three fields, a full contract needs a whole setup
		contract = frappe.new_doc("Booking Contract")
		contract.update(
			{
				"name": f"EMAIL-CONTRACT-{frappe.generate_hash(length=8)}",
				"customer": "_Test Customer",
				"contact_person": self.contact.name,
				"email": email,
				"status": status,
				"docstatus": docstatus,
			}
		)
		contract.db_insert()
		return contract.name

	def _subscription(self, status):
		subscription = frappe.new_doc("Subscription")
		subscription.update(
			{
				"name": f"EMAIL-SUB-{frappe.generate_hash(length=8)}",
				"contact_person": self.contact.name,
				"contact_email": "former@example.com",
				"status": status,
			}
		)
		subscription.db_insert()
		return subscription.name

	def _change_email(self):
		self.contact.email_ids[0].email_id = "new@example.com"
		self.contact.save(ignore_permissions=True)

	def test_open_contracts_and_subscriptions_follow_the_contact_email(self):
		active = self._contract("Active")
		draft = self._contract("Draft", docstatus=0, email=None)
		running = self._subscription("Active")
		self._change_email()

		outdated = {(d.doctype, d.name) for d in get_documents_with_outdated_email(self.contact.name)}
		self.assertEqual(
			outdated, {("Booking Contract", active), ("Booking Contract", draft), ("Subscription", running)}
		)

		update_contact_email(self.contact.name)

		self.assertEqual(frappe.db.get_value("Booking Contract", active, "email"), "new@example.com")
		self.assertEqual(frappe.db.get_value("Booking Contract", draft, "email"), "new@example.com")
		self.assertEqual(frappe.db.get_value("Subscription", running, "contact_email"), "new@example.com")
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{"reference_doctype": "Booking Contract", "reference_name": active, "comment_type": "Info"},
			)
		)
		self.assertEqual(get_documents_with_outdated_email(self.contact.name), [])

	def test_closed_documents_keep_their_email(self):
		terminated = self._contract("Terminated")
		cancelled = self._contract("Cancelled", docstatus=2)
		stopped = self._subscription("Cancelled")
		self._change_email()

		self.assertEqual(get_documents_with_outdated_email(self.contact.name), [])
		update_contact_email(self.contact.name)

		self.assertEqual(frappe.db.get_value("Booking Contract", terminated, "email"), "former@example.com")
		self.assertEqual(frappe.db.get_value("Booking Contract", cancelled, "email"), "former@example.com")
		self.assertEqual(frappe.db.get_value("Subscription", stopped, "contact_email"), "former@example.com")

	def test_email_case_is_not_a_change(self):
		self._contract("Active", email="Former@Example.com")

		self.assertEqual(get_documents_with_outdated_email(self.contact.name), [])
