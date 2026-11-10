# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe

from bookings.bookings.doctype.resource_booking.resource_booking import (
	search_transactions_with_unbooked_items,
)
from bookings.tests.utils import BookingsTestSuite


class TestAddToTransaction(BookingsTestSuite):
	def make_quotation(self):
		return frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": "_Test Customer",
				"company": "_Test Company",
				"items": [{"item_code": "_Test Item", "qty": 1, "rate": 100}],
			}
		).insert(ignore_permissions=True)

	def search(self, txt):
		return [
			row.name
			for row in search_transactions_with_unbooked_items(
				"Quotation", txt, "name", 0, 20, {"docstatus": ["!=", 2]}, as_dict=True
			)
		]

	def test_quotation_with_an_unbooked_item_is_found(self):
		quotation = self.make_quotation()
		self.assertIn(quotation.name, self.search(quotation.name))

	def test_quotation_with_all_items_booked_is_not_found(self):
		quotation = self.make_quotation()
		frappe.db.set_value("Quotation Item", quotation.items[0].name, "resource_booking", "BOOKING-0001")
		self.assertNotIn(quotation.name, self.search(quotation.name))

	def test_only_bookable_transactions_can_be_searched(self):
		with self.assertRaises(frappe.ValidationError):
			search_transactions_with_unbooked_items("User", "", "name", 0, 20, {})
