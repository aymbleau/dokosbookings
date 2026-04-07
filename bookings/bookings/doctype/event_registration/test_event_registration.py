# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import os
import shutil

import frappe
from frappe.utils import add_days, get_site_path, nowdate

from bookings.bookings.doctype.event_registration.event.event import get_registrant_emails
from bookings.bookings.doctype.event_registration.event_registration import (
	DuplicateRegistrationEmail,
	cancel_registration,
	register_to_event,
)
from bookings.tests.utils import BookingsTestSuite


class TestEventRegistration(BookingsTestSuite):
	"""
	Integration tests for EventRegistration.
	Use this class for testing interactions between multiple components.
	"""

	def tearDown(self):
		super().tearDown()

	def _create_test_event(self, **kwargs):
		defaults = {
			"doctype": "Event",
			"subject": f"Test Event {frappe.generate_hash(length=6)}",
			"starts_on": f"{add_days(nowdate(), 7)} 10:00:00",
			"event_type": "Public",
			"published": 1,
			"allow_registrations": 1,
			"allow_cancellations": 1,
			"max_number_of_registrations": 0,
		}
		defaults.update(kwargs)
		event = frappe.get_doc(defaults)
		event.insert(ignore_permissions=True)
		return event

	def test_validate_image_is_public(self):
		file_content = b"test content"
		file_name = f"test_private_image_{frappe.generate_hash(length=8)}.png"
		private_file_doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": file_name,
				"content": file_content,
				"is_private": True,
			}
		)
		private_file_doc.insert()
		private_url = private_file_doc.file_url

		self.assertTrue(private_file_doc.is_private)
		self.assertTrue(private_url.startswith("/private/"))

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "Test Event for Image Validation",
				"starts_on": "2026-02-04 12:00:00",
				"event_type": "Public",
				"image": private_file_doc.file_url,
			}
		)
		event.insert()

		self.assertFalse(event.image.startswith("/private/"))

		file_doc = frappe.get_doc("File", private_file_doc.name)
		file_doc.is_private = True
		file_doc.save()

		source_path = get_site_path(private_file_doc.file_url.strip("/"))
		destination_path = get_site_path("public", "files", private_file_doc.file_name)

		if os.path.exists(source_path):
			shutil.copyfile(source_path, destination_path)

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "Test Event for Image Validation",
				"starts_on": "2026-02-04 12:00:00",
				"event_type": "Public",
				"image": private_file_doc.file_url,
			}
		)

		with self.assertRaises(FileExistsError):
			event.insert()

	def test_register_to_event_creates_registration(self):
		event = self._create_test_event()

		reg = register_to_event(
			event.name,
			frappe.as_json(
				{"first_name": "Alice", "last_name": "Martin", "email": "alice.martin@test.example"}
			),
		)

		self.assertIsNotNone(reg)
		self.assertEqual(reg.docstatus, 1)
		self.assertEqual(reg.event, event.name)

	def test_duplicate_registration_blocked(self):
		event = self._create_test_event()

		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Bob", "last_name": "Durand", "email": "bob.durand@test.example"}),
		)

		with self.assertRaises(DuplicateRegistrationEmail):
			register_to_event(
				event.name,
				frappe.as_json(
					{"first_name": "Bob", "last_name": "Durand", "email": "bob.durand@test.example"}
				),
			)

	def test_event_capacity_enforced(self):
		from bookings.bookings.doctype.event_registration.event.event import EventIsFull

		event = self._create_test_event(
			max_number_of_registrations=1,
			allow_multiple_registrations=1,
		)

		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Eve", "last_name": "Petit", "email": "eve.petit@test.example"}),
		)

		with self.assertRaises(EventIsFull):
			register_to_event(
				event.name,
				frappe.as_json(
					{"first_name": "Frank", "last_name": "Grand", "email": "frank.grand@test.example"}
				),
			)

	def test_cancel_registration_cancels_document(self):
		event = self._create_test_event()

		frappe.set_user("Administrator")
		reg = register_to_event(
			event.name,
			frappe.as_json({"first_name": "Admin", "last_name": "User", "email": "admin@example.com"}),
		)
		self.assertEqual(reg.docstatus, 1)

		cancel_registration(event.name)

		reg.reload()
		self.assertEqual(reg.docstatus, 2)

	def test_cancellation_blocked_when_not_allowed(self):
		event = self._create_test_event(allow_cancellations=0)

		frappe.set_user("Administrator")
		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Admin", "last_name": "User", "email": "admin@example.com"}),
		)

		with self.assertRaises(frappe.exceptions.ValidationError):
			cancel_registration(event.name)

	def test_get_registrant_emails_returns_confirmed_emails(self):
		event = self._create_test_event(allow_multiple_registrations=1)

		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Alice", "last_name": "Martin", "email": "alice.martin@test.example"}),
		)
		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Bob", "last_name": "Durand", "email": "bob.durand@test.example"}),
		)

		emails = get_registrant_emails(event.name)
		self.assertIn("alice.martin@test.example", emails)
		self.assertIn("bob.durand@test.example", emails)
		self.assertEqual(len(emails), 2)

	def test_get_registrant_emails_excludes_cancelled(self):
		event = self._create_test_event()

		frappe.set_user("Administrator")
		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Admin", "last_name": "User", "email": "admin@test.example"}),
		)
		cancel_registration(event.name)

		emails = get_registrant_emails(event.name)
		self.assertEqual(emails, [])

	def test_get_registrant_emails_deduplicates(self):
		event = self._create_test_event(allow_multiple_registrations=1)

		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Alice", "last_name": "Martin", "email": "alice.martin@test.example"}),
		)
		register_to_event(
			event.name,
			frappe.as_json({"first_name": "Alice", "last_name": "Martin 2", "email": "alice.martin@test.example"}),
		)

		emails = get_registrant_emails(event.name)
		self.assertEqual(len(emails), 1)
		self.assertEqual(emails[0], "alice.martin@test.example")

	def test_get_registrant_emails_empty_event(self):
		event = self._create_test_event()
		emails = get_registrant_emails(event.name)
		self.assertEqual(emails, [])
