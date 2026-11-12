# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, nowdate

from bookings.bookings.utils.pricing import get_default_price_list
from bookings.patches.create_registration_items_for_paid_event_forms import execute as migrate_events
from bookings.tests.utils import BookingsTestSuite


class TestPatchRegistrationItems(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		if not frappe.db.has_column("Web Form", "accept_payment"):
			self.skipTest("The payments app adds « Accept Payment » to Web Form")
		self.web_form = self.make_paid_web_form()

	def make_paid_web_form(self):
		suffix = frappe.generate_hash(length=6)
		web_form = frappe.get_doc(
			{
				"doctype": "Web Form",
				"title": f"Paid registration {suffix}",
				"route": f"paid-registration-{suffix}",
				"doc_type": "Event Registration",
				"module": "Bookings",
				"published": 1,
				"web_form_fields": [{"fieldname": "email", "fieldtype": "Data", "label": "Email"}],
			}
		).insert(ignore_permissions=True)
		# Payment web forms are refused on new events: switch the form once the event is set up,
		# as on a site that used them before.
		web_form.db_set({"accept_payment": 1, "amount_based_on_field": 1, "amount_field": "amount"})
		return web_form

	def make_event(self, **kwargs):
		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": f"Paid workshop {frappe.generate_hash(length=6)}",
				"starts_on": f"{add_days(nowdate(), 7)} 10:00:00",
				"event_type": "Public",
				"published": 1,
				"allow_registrations": 1,
				**kwargs,
			}
		).insert(ignore_permissions=True)
		event.db_set({"registration_form": self.web_form.name, "registration_amount": 30})
		return event

	def test_paid_form_event_gets_a_priced_registration_item(self):
		event = self.make_event()

		migrate_events()

		item_code = frappe.db.get_value("Event", event.name, "registration_item_code")
		self.assertTrue(item_code)
		self.assertIn(event.subject, item_code)
		self.assertEqual(frappe.db.get_value("Item", item_code, "is_stock_item"), 0)
		self.assertEqual(
			frappe.db.get_value(
				"Item Price",
				{"item_code": item_code, "price_list": get_default_price_list(), "selling": 1},
				"price_list_rate",
			),
			30,
		)
		# The web form is not changed
		self.assertEqual(frappe.db.get_value("Web Form", self.web_form.name, "accept_payment"), 1)
		self.assertEqual(frappe.db.get_value("Event", event.name, "registration_form"), self.web_form.name)

	def test_rerun_creates_no_duplicate(self):
		event = self.make_event()
		migrate_events()
		item_code = frappe.db.get_value("Event", event.name, "registration_item_code")

		migrate_events()
		# Item set, then removed by hand: the rerun reuses the Item it created
		frappe.db.set_value("Event", event.name, "registration_item_code", None)
		migrate_events()

		self.assertEqual(frappe.db.get_value("Event", event.name, "registration_item_code"), item_code)
		self.assertEqual(frappe.db.count("Item", {"item_code": item_code}), 1)
		self.assertEqual(frappe.db.count("Item Price", {"item_code": item_code}), 1)

	def test_event_with_registration_item_is_untouched(self):
		existing_item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"EVT-REG-{frappe.generate_hash(length=6)}",
				"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
				"stock_uom": frappe.db.get_value("UOM", {}, "name"),
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)
		event = self.make_event(registration_item_code=existing_item.name)

		migrate_events()

		self.assertEqual(
			frappe.db.get_value("Event", event.name, "registration_item_code"), existing_item.name
		)
		self.assertFalse(frappe.db.exists("Item", {"item_code": ("like", f"%({event.name})")}))
