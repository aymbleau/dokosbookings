# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe.tests import IntegrationTestCase

from bookings.bookings.utils.web_prices import BookingsUnsupportedUOM

from frappe.utils import add_to_date, now_datetime

if TYPE_CHECKING:
	from erpnext.stock.doctype.item.item import Item
	from webshop.webshop.doctype.website_item.website_item import WebsiteItem

	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource
	from bookings.bookings.doctype.booking_settings.booking_settings import BookingSettings


class TestBookingResource(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		# Skip automatic test record loading (ERPNext fixture cascade).
		# Each test creates its own data and rolls back in tearDown.
		frappe.local.test_objects.setdefault("Booking Resource", [])
		super().setUpClass()

	def tearDown(self) -> None:
		frappe.db.rollback()
		return super().tearDown()

	def _setup_booking_settings(self):
		frappe.new_doc("UOM", uom_name="3 months").insert(ignore_if_duplicate=True)
		frappe.new_doc("UOM", uom_name="Half-day").insert(ignore_if_duplicate=True)

		booking_settings: "BookingSettings" = frappe.get_single("Booking Settings")  # type: ignore
		booking_settings.minute_uom = "Minute"
		booking_settings.month_uom = "Month"
		booking_settings.venue_units_of_measure = []
		booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Hour", "duration": 3600})
		booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Half-day", "duration": 3 * 3600})
		booking_settings.append("venue_units_of_measure", {"unit_of_measure": "Day", "duration": 7 * 3600})
		booking_settings.venue_long_uoms = []
		booking_settings.append(
			"venue_long_uoms", {"from_uom": "3 months", "target_type": "Month", "value": 3}
		)
		booking_settings.save()

	def _make_resource(self, label, prices) -> "BookingResource":
		resource: "BookingResource" = frappe.new_doc("Booking Resource")  # type: ignore
		resource.disabled = 0
		resource.item_group = "Services"
		resource.label = label
		resource.published = 1
		resource.simultaneous_bookings_allowed = 1
		for price in prices:
			resource.append("prices", price)
		resource.save()
		return resource

	@IntegrationTestCase.change_settings("Webshop Settings", {"price_list": "Standard Selling"})
	def test_website_prices(self):
		self._setup_booking_settings()

		resource = self._make_resource("Test", [
			{"uom": "Month", "rate": 2000},
			{"uom": "Hour", "rate": 25},
			{"uom": "Day", "rate": 150},
			{"uom": "3 months", "rate": 5000},
		])

		# Basic checks
		self.assertEqual(resource.item, "Test (Bookings)")
		self.assertTrue(resource.website_item)

		# Check that Item properties are set from the resource
		item: "Item" = frappe.get_doc("Item", resource.item)  # type: ignore
		self.assertEqual(item.item_group, "Services")
		self.assertEqual(item.sales_uom, "Month")
		self.assertEqual(item.stock_uom, "Month")
		self.assertEqual(len(item.uoms), 4)

		# Check that Website Item properties are set from the resource
		web_item: "WebsiteItem" = frappe.get_doc("Website Item", resource.website_item)  # type: ignore
		self.assertEqual(web_item.route, resource.route)

		# Test that non-convertible UOMs are not allowed
		with self.assertRaises(BookingsUnsupportedUOM):
			resource.append("prices", {"uom": "Meter", "rate": 25})
			resource.save()

		# Test website prices
		expected_prices = {
			"3 months = 3 x Month (Month) $5000 #long",
			"Day = 420 x Minute (Minute) $150 #short",
			"Hour = 60 x Minute (Minute) $25 #short",
			"Month = 1 x Month (Month) $2000 #long",
		}
		prices = list()
		for price in resource.get_website_prices():
			prices.append(
				f"{price.from_uom} = {price.conversion_factor:g} x {price.to_uom} ({price.target_type}) ${price.rate:g} #{price.selector or 'short'}"
			)
		self.assertSetEqual(set(prices), expected_prices)

	@IntegrationTestCase.change_settings("Webshop Settings", {"price_list": "Standard Selling"})
	def test_website_prices_filters_by_price_list(self):
		self._setup_booking_settings()

		other_price_list = frappe.get_doc({
			"doctype": "Price List",
			"price_list_name": "_Test Buying List",
			"buying": 1,
			"selling": 0,
		}).insert(ignore_if_duplicate=True)

		resource = self._make_resource("Test PL Filter", [
			{"uom": "Hour", "rate": 25, "price_list": "Standard Selling"},
			{"uom": "Hour", "rate": 99, "price_list": other_price_list.name},
			{"uom": "Day", "rate": 150, "price_list": "Standard Selling"},
		])

		uoms = [p.uom for p in resource.get_website_prices()]
		self.assertEqual(uoms, ["Hour", "Day"])

	@IntegrationTestCase.change_settings("Webshop Settings", {"price_list": "Standard Selling"})
	def test_website_prices_deduplicates_by_uom(self):
		self._setup_booking_settings()

		resource = self._make_resource("Test UOM Dedup", [
			{"uom": "Day", "rate": 238},
			{"uom": "Hour", "rate": 20},
			{"uom": "Day", "rate": 150},
		])

		uoms = [p.uom for p in resource.get_website_prices()]
		self.assertEqual(uoms.count("Day"), 1)


class TestLinkedResources(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		frappe.local.test_objects.setdefault("Booking Resource", [])
		super().setUpClass()

	def setUp(self) -> None:
		super().setUp()
		# Linked resources with qty > 1 require simultaneous bookings
		frappe.db.set_single_value("Booking Settings", "enable_simultaneous_booking", 1)

	def tearDown(self) -> None:
		frappe.db.rollback()
		return super().tearDown()

	def _make_resource(self, label, simultaneous_bookings_allowed=1) -> "BookingResource":
		frappe.flags.no_uom_validation = True
		resource: "BookingResource" = frappe.new_doc("Booking Resource")  # type: ignore
		resource.disabled = 1
		resource.item_group = "Services"
		resource.label = label
		resource.simultaneous_bookings_allowed = simultaneous_bookings_allowed
		resource.save()
		frappe.flags.no_uom_validation = False
		return resource

	def _make_booking(self, resource_name) -> "ResourceBooking":
		now = now_datetime()
		booking = frappe.get_doc({
			"doctype": "Resource Booking",
			"booking_resource": resource_name,
			"starts_on": now,
			"ends_on": add_to_date(now, hours=1),
			"status": "Not confirmed",
		})
		booking.insert(ignore_permissions=True)
		return booking

	def _get_children(self, parent_booking_name):
		return frappe.get_all(
			"Resource Booking",
			filters={"parent_resource_booking": parent_booking_name},
			fields=["name", "booking_resource", "status"],
		)

	def test_linked_resources_create_child_bookings(self):
		parent = self._make_resource("_Test Parent LR")
		child_a = self._make_resource("_Test Child A LR")
		child_b = self._make_resource("_Test Child B LR", simultaneous_bookings_allowed=2)

		parent.append("linked_resources", {"booking_resource": child_a.name, "qty": 1})
		parent.append("linked_resources", {"booking_resource": child_b.name, "qty": 2})
		parent.save()

		booking = self._make_booking(parent.name)
		children = self._get_children(booking.name)

		resources = [c.booking_resource for c in children]
		self.assertEqual(resources.count(child_a.name), 1)
		self.assertEqual(resources.count(child_b.name), 2)
		self.assertEqual(len(children), 3)

	def test_linked_resources_propagate_time_changes(self):
		parent = self._make_resource("_Test Parent Time LR")
		child = self._make_resource("_Test Child Time LR")

		parent.append("linked_resources", {"booking_resource": child.name, "qty": 1})
		parent.save()

		booking = self._make_booking(parent.name)
		children = self._get_children(booking.name)
		self.assertEqual(len(children), 1)

		new_end = add_to_date(booking.ends_on, hours=1)
		booking.ends_on = new_end
		booking.save()

		child_booking = frappe.get_doc("Resource Booking", children[0].name)
		self.assertEqual(child_booking.ends_on, new_end)

	def test_linked_resources_cancel_excess_on_qty_reduction(self):
		parent = self._make_resource("_Test Parent Qty LR")
		child = self._make_resource("_Test Child Qty LR", simultaneous_bookings_allowed=3)

		parent.append("linked_resources", {"booking_resource": child.name, "qty": 3})
		parent.save()

		booking = self._make_booking(parent.name)
		self.assertEqual(len(self._get_children(booking.name)), 3)

		# Reduce qty from 3 to 1
		parent.linked_resources[0].qty = 1
		parent.save()

		# Re-save the booking to trigger sync
		booking.reload()
		booking.save()

		children = self._get_children(booking.name)
		active = [c for c in children if c.status != "Cancelled"]
		cancelled = [c for c in children if c.status == "Cancelled"]
		self.assertEqual(len(active), 1)
		self.assertEqual(len(cancelled), 2)

	def test_linked_resources_keep_children_on_removal(self):
		parent = self._make_resource("_Test Parent Orphan LR")
		child = self._make_resource("_Test Child Orphan LR")

		parent.append("linked_resources", {"booking_resource": child.name, "qty": 1})
		parent.save()

		booking = self._make_booking(parent.name)
		self.assertEqual(len(self._get_children(booking.name)), 1)

		# Remove the linked resource from config — existing child bookings stay
		parent.linked_resources = []
		parent.save()

		booking.reload()
		booking.save()

		children = self._get_children(booking.name)
		self.assertEqual(len(children), 1)
		self.assertEqual(children[0].status, "Not confirmed")

	def test_self_reference_rejected(self):
		resource = self._make_resource("_Test Self Ref LR")
		resource.append("linked_resources", {"booking_resource": resource.name, "qty": 1})
		with self.assertRaises(frappe.ValidationError):
			resource.save()
