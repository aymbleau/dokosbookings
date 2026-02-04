# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import shutil
import os
import frappe

from frappe.tests import IntegrationTestCase, UnitTestCase
from frappe.utils import get_site_path


# On IntegrationTestCase, the doctype test records and all
# link-field test record dependencies are recursively loaded
# Use these module variables to add/remove to/from that list
EXTRA_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]
IGNORE_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]


class UnitTestEventRegistration(UnitTestCase):
	"""
	Unit tests for EventRegistration.
	Use this class for testing individual functions and methods.
	"""

	pass


class IntegrationTestEventRegistration(IntegrationTestCase):
	"""
	Integration tests for EventRegistration.
	Use this class for testing interactions between multiple components.
	"""
	@classmethod
	def tearDownClass(cls):
		super().tearDownClass()

	def test_validate_image_is_public(self):
		file_content = b"test content"
		file_name = "test_private_image.png"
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

		# 2. Perform the manual physical copy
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


