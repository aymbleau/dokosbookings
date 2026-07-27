# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import UnitTestCase

from bookings.ui.api_handlers.book import book_new_slot


class TestBookNewSlot(UnitTestCase):
	def test_falsy_web_item_raises_clean_error(self):
		"""book_new_slot must reject a falsy web_item with a clear error.

		Regression guard for dokos/bookings#183: the resource API legitimately
		returns website_item = None, so the frontend pickers post web_item=None.
		The handler must short-circuit to "Booking resource not found" instead of
		widening the annotation and then letting the inline Website Item lookup
		raise an opaque DoesNotExist / "Not Published". The guard lives at the very
		top of book_new_slot, before any DB access, so no fixtures are needed here.
		"""
		for empty in (None, ""):
			with self.subTest(web_item=empty):
				with self.assertRaises(frappe.ValidationError) as ctx:
					book_new_slot(
						web_item=empty,
						start="2026-06-22T08:00:00Z",
						end="2026-06-22T09:00:00Z",
						uom="Hour",
					)
				self.assertIn("Booking resource not found", str(ctx.exception))

	def test_week_picker_endpoint_is_reachable(self):
		"""The fixed-week picker must reach book_new_slot over HTTP.

		The portal never imports a handler: it posts a dotted path that frappe.handler
		resolves with override_whitelisted_method -> get_attr -> is_whitelisted. Importing
		the handler, as the test above does, bypasses all three -- which is how the picker
		shipped posting a path bookings/ui/api.py did not re-export.
		"""
		method = frappe.get_attr(frappe.override_whitelisted_method("bookings.ui.api.book_new_slot"))
		frappe.is_whitelisted(method)
