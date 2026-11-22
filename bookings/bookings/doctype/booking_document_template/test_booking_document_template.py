# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe

from bookings.bookings.doctype.booking_document_template.booking_document_template import (
	get_applicable_templates,
)
from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.documents import get_portal_document_status


def make_template(conditions=None, published=1):
	return frappe.get_doc(
		{
			"doctype": "Booking Document Template",
			"template_title": f"Certificate {frappe.generate_hash(length=6)}",
			"published": published,
			"conditions": [{"applies_to": a, "value": v} for a, v in (conditions or [])],
		}
	).insert(ignore_permissions=True)


def make_customer(customer_group):
	if not frappe.db.exists("Customer Group", customer_group):
		frappe.get_doc(
			{
				"doctype": "Customer Group",
				"customer_group_name": customer_group,
				"parent_customer_group": "All Customer Groups",
			}
		).insert(ignore_permissions=True)

	return frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": f"Docs Customer {frappe.generate_hash(length=6)}",
			"customer_group": customer_group,
		}
	).insert(ignore_permissions=True)


class IntegrationTestBookingDocumentTemplate(BookingsTestSuite):
	def test_a_template_without_condition_applies_to_everybody(self):
		template = make_template()

		self.assertTrue(template.applies_to("Administrator", None))
		self.assertTrue(template.applies_to("Administrator", make_customer("Docs Group A")))

	def test_customer_group_condition_includes_child_groups(self):
		parent = frappe.get_doc(
			{
				"doctype": "Customer Group",
				"customer_group_name": "Docs Parent Group",
				"parent_customer_group": "All Customer Groups",
				"is_group": 1,
			}
		).insert(ignore_permissions=True).name
		frappe.get_doc(
			{
				"doctype": "Customer Group",
				"customer_group_name": "Docs Child Group",
				"parent_customer_group": parent,
			}
		).insert(ignore_permissions=True)
		template = make_template([("Customer Group", parent)])

		self.assertTrue(template.applies_to("Administrator", make_customer("Docs Child Group")))
		parent_customer = frappe.get_doc({"doctype": "Customer", "customer_group": parent})
		self.assertTrue(template.applies_to("Administrator", parent_customer))
		self.assertFalse(template.applies_to("Administrator", make_customer("Docs Other Group")))
		self.assertFalse(template.applies_to("Administrator", None))

	def test_customer_condition(self):
		customer = make_customer("Docs Group A")
		template = make_template([("Customer", customer.name)])

		self.assertTrue(template.applies_to("Administrator", customer))
		self.assertFalse(template.applies_to("Administrator", make_customer("Docs Group A")))

	def test_role_condition(self):
		template = make_template([("Role", "System Manager")])

		self.assertTrue(template.applies_to("Administrator", None))
		self.assertFalse(template.applies_to("Guest", None))

	def test_one_matching_condition_is_enough(self):
		customer = make_customer("Docs Group A")
		template = make_template([("Role", "System Manager"), ("Customer", customer.name)])

		self.assertTrue(template.applies_to("Guest", customer))
		self.assertTrue(template.applies_to("Administrator", None))
		self.assertFalse(template.applies_to("Guest", None))

	def test_booking_resource_condition(self):
		# Not inserted: the rule is matched against a resource that does not need to exist
		template = frappe.get_doc(
			{
				"doctype": "Booking Document Template",
				"conditions": [{"applies_to": "Booking Resource", "value": "Meeting Room"}],
			}
		)
		get_all = (
			"bookings.bookings.doctype.booking_document_template.booking_document_template.frappe.get_all"
		)

		with patch(get_all, return_value=[{"name": "RB-1"}]) as bookings_of_user:
			self.assertTrue(template.applies_to("Administrator", None))
			filters = bookings_of_user.call_args.kwargs
			self.assertEqual(filters["filters"]["booking_resource"], "Meeting Room")
			self.assertEqual(filters["or_filters"], {"user": "Administrator"})

		with patch(get_all, return_value=[]):
			self.assertFalse(template.applies_to("Administrator", None))

	def test_applicable_templates_are_published_and_matching(self):
		customer = make_customer("Docs Group A")
		everybody = make_template()
		matching = make_template([("Customer", customer.name)])
		other = make_template([("Customer", make_customer("Docs Group A").name)])
		draft = make_template(published=0)

		names = get_applicable_templates("Administrator", customer)

		self.assertIn(everybody.name, names)
		self.assertIn(matching.name, names)
		self.assertNotIn(other.name, names)
		self.assertNotIn(draft.name, names)

	def test_an_applicable_template_without_document_is_missing(self):
		template = make_template()

		last = template.get_last_document_for(user="Guest", customer=make_customer("Docs Group A"))

		self.assertEqual(get_portal_document_status(last), "Missing")

	def test_the_portal_list_only_asks_for_applicable_templates(self):
		from bookings.ui.api_handlers.list import _get_user_list_config

		customer = make_customer("Docs Group A")
		matching = make_template([("Customer", customer.name)])
		other = make_template([("Customer", make_customer("Docs Group A").name)])

		with patch("bookings.ui.api_handlers.list.ui_get_party", return_value=customer):
			config = _get_user_list_config("Booking Document Template")

		names = config["filters"]["name"][1]
		self.assertIn(matching.name, names)
		self.assertNotIn(other.name, names)
