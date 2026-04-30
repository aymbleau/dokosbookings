# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import unittest

import frappe
from frappe.utils import nowdate


class TestCreationGuide(unittest.TestCase):
	def setUp(self) -> None:
		frappe.set_user("Administrator")

	def tearDown(self) -> None:
		frappe.set_user("Administrator")
		for name in frappe.get_all(
			"Bookings Creation Guide", filters={"title": ("like", "_Test%")}, pluck="name"
		):
			frappe.delete_doc("Bookings Creation Guide", name, force=True)

	def _make_guide(self, **kwargs) -> "frappe.Document":
		doc = frappe.new_doc("Bookings Creation Guide")
		doc.title = kwargs.get("title", "_Test Guide")
		doc.summary = kwargs.get("summary", "A test guide")
		doc.status = kwargs.get("status", "Draft")
		doc.author = kwargs.get("author", "Administrator")
		for key, value in kwargs.items():
			setattr(doc, key, value)
		doc.insert(ignore_permissions=True)
		return doc

	def test_slug_auto_generated_from_title(self) -> None:
		doc = self._make_guide(title="_Test Slug Guide")
		self.assertEqual(doc.slug, "_test-slug-guide")

	def test_slug_unique_suffix(self) -> None:
		self._make_guide(title="_Test Dup Guide")
		doc2 = self._make_guide(title="_Test Dup Guide")
		self.assertNotEqual(doc2.slug, "_test-dup-guide")
		self.assertIn("_test-dup-guide", doc2.slug)

	def test_cannot_publish_without_summary(self) -> None:
		doc = self._make_guide(title="_Test No Summary")
		doc.summary = ""
		doc.status = "Published"
		doc.append("stages", {"title": "Stage 1"})
		doc.append("steps", {"title": "Step 1", "stage": "dummy", "stage_idx": 1})
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_cannot_publish_without_stages(self) -> None:
		doc = self._make_guide(title="_Test No Stages")
		doc.status = "Published"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_published_on_set_on_publish(self) -> None:
		doc = self._make_guide(title="_Test Publish Date")
		doc.summary = "Some summary"
		doc.status = "Published"
		doc.append("stages", {"title": "Stage 1"})
		doc.append("steps", {"title": "Step 1", "stage": "dummy", "stage_idx": 1})
		doc.save()
		self.assertEqual(str(doc.published_on), nowdate())

	def test_can_write_author(self) -> None:
		doc = self._make_guide(title="_Test Can Write", author="Administrator")
		self.assertTrue(doc.can_write("Administrator"))

	def test_can_write_co_editor(self) -> None:
		doc = self._make_guide(title="_Test Co Editor", author="Administrator")
		doc.append("co_editors", {"user": "random@example.com"})
		doc.flags.ignore_links = True
		doc.save()
		self.assertTrue(doc.can_write("random@example.com"))

	def test_cannot_write_random_user(self) -> None:
		doc = self._make_guide(title="_Test No Write", author="Administrator")
		self.assertFalse(doc.can_write("random@example.com"))
