# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.tests.utils import make_test_objects
from frappe.utils import nowdate, add_days
from unittest.mock import patch
from frappe import _

test_dependencies = ["Item", "Customer", "Company"]


class TestBookingConfirmation(IntegrationTestCase):
    def setUp(self) -> None:
        make_test_objects("Item", ITEM_RECORDS)
        make_test_objects("Booking Resource", BOOKING_RESOURCE_RECORDS)

        # Clean up existing test data
        frappe.db.sql("DELETE FROM `tabItem Booking` WHERE item = %s", "_Test Bookable Item")
        frappe.db.sql("DELETE FROM `tabSales Order` WHERE customer = %s", "_Test Customer")
        frappe.db.sql("DELETE FROM `tabQuotation` WHERE party_name = %s", "_Test Customer")

        super().setUp()

    def create_test_booking(self):
        """Create a test item booking"""
        booking = frappe.get_doc({
            "doctype": "Item Booking",
            "item": "_Test Bookable Item",
            "starts_on": add_days(nowdate(), 1) + " 10:00:00",
            "ends_on": add_days(nowdate(), 1) + " 12:00:00",
            "status": "Not confirmed",
            "booking_resource": "_Test Meeting Room"
        })
        booking.insert(ignore_permissions=True)
        return booking

    def create_sales_order_with_booking(self, booking=None):
        """Create sales order with item booking"""
        if not booking:
            booking = self.create_test_booking()

        so = frappe.get_doc({
            "doctype": "Sales Order",
            "customer": "_Test Customer",
            "company": "_Test Company",
            "delivery_date": add_days(nowdate(), 5),
            "items": [{
                "item_code": "_Test Bookable Item",
                "qty": 1,
                "rate": 100,
                "item_booking": booking.name
            }]
        })
        so.insert(ignore_permissions=True)
        return so, booking

    def create_quotation_with_booking(self, booking=None):
        """Create quotation with item booking"""
        if not booking:
            booking = self.create_test_booking()

        quotation = frappe.get_doc({
            "doctype": "Quotation",
            "quotation_to": "Customer",
            "party_name": "_Test Customer",
            "company": "_Test Company",
            "items": [{
                "item_code": "_Test Bookable Item",
                "qty": 1,
                "rate": 100,
                "item_booking": booking.name
            }]
        })
        quotation.insert(ignore_permissions=True)
        return quotation, booking

    @IntegrationTestCase.change_settings("Venue Settings", {"desk_booking_confirmation_mode": "On Order"})
    def test_on_order_mode_confirms_immediately(self):
        """Test that 'On Order' mode confirms bookings when SO is submitted"""
        so, booking = self.create_sales_order_with_booking()

        # Initially not confirmed
        self.assertEqual(booking.status, "Not confirmed")

        # Submit sales order
        so.submit()

        # Booking should now be confirmed
        booking_status = frappe.db.get_value("Item Booking", booking.name, "status")
        self.assertEqual(booking_status, "Confirmed")

        # Cleanup
        so.cancel()
        booking.delete()

    @IntegrationTestCase.change_settings("Venue Settings", {"desk_booking_confirmation_mode": "Never"})
    def test_never_mode_keeps_bookings_unconfirmed(self):
        """Test that 'Never' mode keeps bookings unconfirmed"""
        so, booking = self.create_sales_order_with_booking()

        # Submit sales order
        so.submit()

        # Booking should remain not confirmed
        booking_status = frappe.db.get_value("Item Booking", booking.name, "status")
        self.assertEqual(booking_status, "Not confirmed")

        # Cleanup
        so.cancel()
        booking.delete()

    @IntegrationTestCase.change_settings("Venue Settings", {"desk_booking_confirmation_mode": "On Payment"})
    def test_on_payment_mode_with_full_advance(self):
        """Test 'On Payment' mode with full advance payment"""
        so, booking = self.create_sales_order_with_booking()

        # Set full advance payment
        so.advance_paid = so.grand_total
        so.submit()

        # Booking should be confirmed due to full advance
        booking_status = frappe.db.get_value("Item Booking", booking.name, "status")
        self.assertEqual(booking_status, "Confirmed")

        # Cleanup
        so.cancel()
        booking.delete()

    @IntegrationTestCase.change_settings("Venue Settings", {"desk_booking_confirmation_mode": "On Payment"})
    def test_on_payment_mode_without_advance(self):
        """Test 'On Payment' mode without advance payment"""
        so, booking = self.create_sales_order_with_booking()

        # Submit without advance payment
        so.submit()

        # Booking should not be confirmed yet
        booking_status = frappe.db.get_value("Item Booking", booking.name, "status")
        self.assertEqual(booking_status, "Not confirmed")

        # Cleanup
        so.cancel()
        booking.delete()

    @IntegrationTestCase.change_settings("Venue Settings", {"desk_booking_confirmation_mode": "Never"})
    def test_booking_credits_override_never_mode(self):
        """Test that booking credits override 'Never' mode"""
        booking = self.create_test_booking()

        # Set booking to use credits
        frappe.db.set_value("Item Booking", booking.name, "deduct_booking_credits", 1)

        so, _ = self.create_sales_order_with_booking(booking)
        so.submit()

        # Booking should be confirmed despite 'Never' mode
        booking_status = frappe.db.get_value("Item Booking", booking.name, "status")
        self.assertEqual(booking_status, "Confirmed")

        # Cleanup
        so.cancel()
        booking.delete()

    def test_portal_vs_desk_settings_independence(self):
        """Test that portal and desk settings are independent"""
        venue = frappe.get_single("Venue Settings")
        venue.portal_booking_confirmation_mode = "Never"
        venue.desk_booking_confirmation_mode = "On Order"
        venue.save()

        # Verify they are stored independently
        self.assertEqual(venue.portal_booking_confirmation_mode, "Never")
        self.assertEqual(venue.desk_booking_confirmation_mode, "On Order")

# Test data records
ITEM_RECORDS = [
    {
        "doctype": "Item",
        "item_code": "_Test Bookable Item",
        "item_name": "_Test Bookable Item",
        "item_group": "_Test Item Group",
        "is_stock_item": 0,
        "is_sales_item": 1,
        "enable_bookings": 1,
        "stock_uom": "Unit",
        "item_defaults": []
    }
]

BOOKING_RESOURCE_RECORDS = [
    {
        "doctype": "Booking Resource",
        "resource_name": "_Test Meeting Room",
        "resource_type": "Room"
    }
]