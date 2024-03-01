# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe.tests.utils import FrappeTestCase, change_settings

from bookings.bookings.utils.web_prices import BookingsUnsupportedUOM

if TYPE_CHECKING:
	from erpnext.stock.doctype.item.item import Item
	from erpnext.venue.doctype.venue_settings.venue_settings import VenueSettings
	from webshop.webshop.doctype.website_item.website_item import WebsiteItem

	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource


class TestBookingResource(FrappeTestCase):
	def tearDown(self) -> None:
		frappe.db.rollback()
		return super().tearDown()

	@change_settings("Webshop Settings", {"price_list": "Standard Selling"})
	def test_website_prices(self):
		# Create a "3 months" UOM
		frappe.new_doc("UOM", uom_name="3 months").insert()

		# Add conversion factors to Venue Settings
		venue_settings: "VenueSettings" = frappe.get_single("Venue Settings")  # type: ignore
		venue_settings.minute_uom = "Minute"
		venue_settings.month_uom = "Month"
		venue_settings.venue_units_of_measure = []
		venue_settings.append("venue_units_of_measure", {"unit_of_measure": "Hour", "duration": 3600})
		venue_settings.append("venue_units_of_measure", {"unit_of_measure": "Day", "duration": 7 * 3600})
		venue_settings.venue_long_uoms = []
		venue_settings.append(
			"venue_long_uoms", {"from_uom": "3 months", "target_type": "Month", "value": 3}
		)
		venue_settings.save()

		# Create a Booking Resource
		resource: "BookingResource" = frappe.new_doc("Booking Resource")  # type: ignore
		resource.disabled = 0
		resource.item_group = "Services"
		resource.label = "Test"
		resource.published = 1
		resource.simultaneous_bookings_allowed = 1
		resource.append("prices", {"uom": "Month", "rate": 2000})
		resource.append("prices", {"uom": "Hour", "rate": 25})
		resource.append("prices", {"uom": "Day", "rate": 150})
		resource.append("prices", {"uom": "3 months", "rate": 5000})
		resource.save()

		# Basic checks
		self.assertEqual(resource.item, "Test (Bookings)")
		self.assertEqual(resource.website_item, "WEB-ITM-0001")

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
				f"{price.from_uom} = {price.conversion_factor:g} x {price.to_uom} ({price.type}) ${price.rate:g} #{'long' if price.is_long else 'short'}"
			)
		self.assertSetEqual(set(prices), expected_prices)
