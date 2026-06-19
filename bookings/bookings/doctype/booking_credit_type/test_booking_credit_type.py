# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe

from bookings.bookings.doctype.booking_credit_type.booking_credit_type import (
	get_item_uoms,
	get_item_uoms_list,
)
from bookings.tests.utils import BookingsTestSuite

ITEM = "_Test Credit Type Item"


def _make_item():
	if frappe.db.exists("Item", ITEM):
		return
	frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": ITEM,
			"item_name": ITEM,
			"item_group": frappe.get_all("Item Group", limit=1, pluck="name")[0],
			"is_stock_item": 0,
			"stock_uom": "Unit",
			"uoms": [{"uom": "Day", "conversion_factor": 1}],
		}
	).insert(ignore_permissions=True)


class IntegrationTestBookingCreditType(BookingsTestSuite):
	"""Integration tests for BookingCreditType — work item #181 (UOM consistency)."""

	def setUp(self):
		super().setUp()
		# Recreate per test: ERPNextTestSuite.tearDown rolls back the whole
		# transaction after each test, so fixtures created in setUpClass would
		# only survive the first test.
		_make_item()

	def _credit_type(self, uom):
		return frappe.get_doc(
			{
				"doctype": "Booking Credit Type",
				"label": f"Test {uom}",
				"item": ITEM,
				"uom": uom,
				"credits": 1,
			}
		)

	def test_get_item_uoms_list_includes_stock_uom_and_conversions(self):
		uoms = get_item_uoms_list(ITEM)
		self.assertIn("Unit", uoms)  # stock_uom
		self.assertIn("Day", uoms)  # uoms table
		self.assertEqual(len(uoms), len(set(uoms)))  # no duplicates

	def test_query_helper_returns_item_uoms(self):
		rows = get_item_uoms("UOM", "", "name", 0, 20, {"item": ITEM})
		returned = {row[0] for row in rows}
		self.assertEqual(returned, {"Unit", "Day"})

	def test_query_helper_filters_on_txt(self):
		rows = get_item_uoms("UOM", "da", "name", 0, 20, {"item": ITEM})
		self.assertEqual([row[0] for row in rows], ["Day"])

	def test_valid_uom_saves(self):
		doc = self._credit_type("Day")
		doc.insert(ignore_permissions=True)
		self.assertTrue(doc.name)

	def test_invalid_uom_raises(self):
		doc = self._credit_type("Month")  # exists as UOM but not configured on the item
		self.assertRaises(frappe.ValidationError, doc.insert, ignore_permissions=True)

	def test_changing_item_with_stale_uom_raises(self):
		doc = self._credit_type("Day")
		doc.insert(ignore_permissions=True)
		# Simulate a server-side edit leaving a UOM the item does not support.
		doc.uom = "Month"
		self.assertRaises(frappe.ValidationError, doc.save, ignore_permissions=True)
