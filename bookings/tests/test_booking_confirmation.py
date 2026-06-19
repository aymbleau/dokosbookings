# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

try:
	from erpnext.selling.doctype.quotation.quotation import make_sales_order
except ImportError:
	from erpnext.selling.doctype.quotation.mapper import make_sales_order
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.utils import add_days, nowdate

from bookings.tests.utils import BookingsTestSuite

test_dependencies = ["Customer", "Item", "Company"]


class TestBookingConfirmation(BookingsTestSuite):
	def setUp(self) -> None:
		super().setUp()
		frappe.set_user("Administrator")

		# Store original booking settings
		booking_settings = frappe.get_single("Booking Settings")
		self.original_desk_mode = booking_settings.desk_booking_confirmation_mode
		self.original_portal_mode = booking_settings.portal_booking_confirmation_mode
		self.original_multi_company = booking_settings.enable_multi_companies

		booking_settings.enable_multi_companies = 0
		booking_settings.enable_simultaneous_booking = True
		booking_settings.enable_multi_companies = 0
		booking_settings.save()

		# Create test objects (Item will be auto-created by Booking Resource)
		if not frappe.db.exists("Booking Resource", BOOKING_RESOURCE["label"]):
			frappe.get_doc(BOOKING_RESOURCE).insert()

	def tearDown(self):
		frappe.db.rollback()
		# Restore original booking settings
		booking_settings = frappe.get_single("Booking Settings")
		booking_settings.desk_booking_confirmation_mode = self.original_desk_mode
		booking_settings.portal_booking_confirmation_mode = self.original_portal_mode
		booking_settings.enable_multi_companies = getattr(self, "original_multi_company", 0)
		booking_settings.save()
		super().tearDown()

	def create_test_booking(self):
		"""Create a test resource booking"""
		booking = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"starts_on": add_days(nowdate(), 1) + " 10:00:00",
				"ends_on": add_days(nowdate(), 1) + " 12:00:00",
				"status": "Not confirmed",
				"booking_resource": "_Test Meeting Room",
			}
		)
		booking.insert(ignore_permissions=True)
		return booking

	def create_sales_order_with_booking(self, booking=None, type="portal"):
		"""Create sales order with resource booking"""
		if not booking:
			booking = self.create_test_booking()

		so = frappe.get_doc(
			{
				"doctype": "Sales Order",
				"customer": "_Test Customer",
				"company": "_Test Company",
				"order_type": "Shopping Cart" if type == "portal" else "Sales",
				"delivery_date": add_days(nowdate(), 5),
				"items": [
					{
						"item_code": "_Test Meeting Room (Bookings)",
						"qty": 1,
						"rate": 100,
						"resource_booking": booking.name,
					}
				],
			}
		)
		so.insert(ignore_permissions=True)
		return so, booking

	def create_quotation_with_booking(self, booking=None, type="portal"):
		"""Create quotation with resource booking"""
		if not booking:
			booking = self.create_test_booking()

		quotation = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": "_Test Customer",
				"company": "_Test Company",
				"order_type": "Shopping Cart" if type == "portal" else "Sales",
				"items": [
					{
						"item_code": "_Test Meeting Room (Bookings)",
						"qty": 1,
						"rate": 100,
						"resource_booking": booking.name,
					}
				],
			}
		)
		quotation.insert(ignore_permissions=True)
		return quotation, booking

	@BookingsTestSuite.change_settings("Booking Settings", {"desk_booking_confirmation_mode": "On Order"})
	def test_desk_on_order_mode_confirms_immediately(self):
		"""Test that 'On Order' mode confirms bookings when SO is submitted"""
		so, booking = self.create_sales_order_with_booking(type="desk")

		# Initially not confirmed
		self.assertEqual(booking.status, "Not confirmed")

		# Submit sales order
		so.submit()

		# Booking should now be confirmed
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"desk_booking_confirmation_mode": "Never"})
	def test_desk_never_mode_keeps_bookings_unconfirmed(self):
		"""Test that 'Never' mode keeps bookings unconfirmed"""
		qtn, booking = self.create_quotation_with_booking(type="desk")

		# Submit quotation
		qtn.submit()

		# Test Order
		so = make_sales_order(qtn.name)
		so.skip_delivery_note = 1
		so.submit()

		# Test Payment
		si = make_sales_invoice(so.name)
		si.submit()
		pe = get_payment_entry("Sales Invoice", si.name)
		pe.submit()

		# Booking should remain not confirmed
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Not confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"desk_booking_confirmation_mode": "On Payment"})
	def test_desk_on_payment_mode_with_full_advance(self):
		"""Test 'On Payment' mode with full advance payment"""
		so, booking = self.create_sales_order_with_booking(type="desk")

		# Set full advance payment
		so.advance_paid = so.grand_total
		so.submit()

		# Booking should be confirmed due to full advance
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"desk_booking_confirmation_mode": "On Payment"})
	def test_full_advance_confirms_despite_rounding_gap(self):
		"""A rounded cash advance must confirm even when it trails grand_total.

		Regression: multi-decimal currencies round the advance below grand_total, so an
		exact `grand_total == advance_paid` check missed and the booking stayed unconfirmed.
		"""
		so, booking = self.create_sales_order_with_booking(type="desk")
		so.submit()

		# Multi-decimal order whose cash advance is rounded just below grand_total
		frappe.db.set_value("Sales Order", so.name, "advance_paid", 86.86)
		so.grand_total = 86.863
		so.rounded_total = 86.86
		so.update_item_bookings()

		self.assertEqual(frappe.db.get_value("Resource Booking", booking.name, "status"), "Confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"desk_booking_confirmation_mode": "On Payment"})
	def test_on_payment_mode_without_advance(self):
		"""Test 'On Payment' mode without advance payment"""
		so, booking = self.create_sales_order_with_booking(type="desk")

		# Submit without advance payment
		so.submit()

		# Booking should not be confirmed yet
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Not confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"desk_booking_confirmation_mode": "On Payment"})
	def test_desk_on_payment_mode_confirms_when_invoice_paid(self):
		"""'On Payment' must confirm the booking once its invoice is fully paid.

		Regression: a payment is booked against the invoice, not the order, so the
		order's confirmation logic was never re-run and the booking stayed unconfirmed
		even though the invoice was Paid.
		"""
		so, booking = self.create_sales_order_with_booking(type="desk")
		so.submit()

		# Not confirmed until the invoice is actually paid
		self.assertEqual(frappe.db.get_value("Resource Booking", booking.name, "status"), "Not confirmed")

		si = make_sales_invoice(so.name)
		si.submit()
		self.assertEqual(frappe.db.get_value("Resource Booking", booking.name, "status"), "Not confirmed")

		pe = get_payment_entry("Sales Invoice", si.name)
		pe.submit()

		# Invoice is now Paid -> booking must be confirmed
		self.assertEqual(frappe.db.get_value("Sales Invoice", si.name, "status"), "Paid")
		self.assertEqual(frappe.db.get_value("Resource Booking", booking.name, "status"), "Confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"desk_booking_confirmation_mode": "Never"})
	def test_booking_credits_override_never_mode(self):
		"""Test that booking credits override 'Never' mode"""
		booking = self.create_test_booking()

		# Set booking to use credits
		frappe.db.set_value("Resource Booking", booking.name, "deduct_booking_credits", 1)

		so, _ = self.create_sales_order_with_booking(booking, type="desk")
		so.submit()

		# Booking should be confirmed despite 'Never' mode
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"portal_booking_confirmation_mode": "On Order"})
	def test_portal_on_order_mode(self):
		"""Test that portal 'On Order' mode confirms bookings on quotation submit"""
		so, booking = self.create_sales_order_with_booking(type="portal")

		# Initially not confirmed
		self.assertEqual(booking.status, "Not confirmed")

		# Submit quotation (portal context)
		so.submit()

		# Booking should be confirmed
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"portal_booking_confirmation_mode": "Never"})
	def test_portal_never_mode(self):
		"""Test that portal 'Never' mode keeps bookings unconfirmed"""
		qtn, booking = self.create_quotation_with_booking(type="portal")

		# Submit quotation
		qtn.submit()

		# Test Order
		so = make_sales_order(qtn.name)
		so.skip_delivery_note = 1
		so.submit()

		# Test Payment
		si = make_sales_invoice(so.name)
		si.submit()
		pe = get_payment_entry("Sales Invoice", si.name)
		pe.submit()

		# Booking should remain not confirmed
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Not confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"portal_booking_confirmation_mode": "On Payment"})
	def test_portal_on_payment_mode(self):
		"""Test that portal 'On Payment' mode keeps bookings unconfirmed on quotation submit"""
		qtn, booking = self.create_quotation_with_booking(type="portal")

		# Submit quotation
		qtn.submit()

		# Booking should remain not confirmed (waiting for payment)
		booking_status = frappe.db.get_value("Resource Booking", booking.name, "status")
		self.assertEqual(booking_status, "Not confirmed")

	@BookingsTestSuite.change_settings("Booking Settings", {"portal_booking_confirmation_mode": "On Payment"})
	def test_portal_on_payment_mode_confirms_when_invoice_paid(self):
		"""Portal 'On Payment' must confirm the booking once its invoice is fully paid."""
		so, booking = self.create_sales_order_with_booking(type="portal")
		so.skip_delivery_note = 1
		so.submit()
		self.assertEqual(frappe.db.get_value("Resource Booking", booking.name, "status"), "Not confirmed")

		si = make_sales_invoice(so.name)
		si.submit()
		pe = get_payment_entry("Sales Invoice", si.name)
		pe.submit()

		self.assertEqual(frappe.db.get_value("Sales Invoice", si.name, "status"), "Paid")
		self.assertEqual(frappe.db.get_value("Resource Booking", booking.name, "status"), "Confirmed")

	@BookingsTestSuite.change_settings(
		"Booking Settings",
		{"portal_booking_confirmation_mode": "On Payment", "desk_booking_confirmation_mode": "On Order"},
	)
	def test_portal_and_desk_use_different_settings(self):
		"""Test that portal and desk operations use their respective settings"""
		# Test desk behavior (should use "On Order")
		so, booking1 = self.create_sales_order_with_booking(type="desk")
		so.submit()
		booking1_status = frappe.db.get_value("Resource Booking", booking1.name, "status")
		self.assertEqual(booking1_status, "Confirmed")

		# Test portal behavior (should use "On Payment", so not confirmed yet)
		qtn, booking2 = self.create_quotation_with_booking(type="portal")
		qtn.submit()
		booking2_status = frappe.db.get_value("Resource Booking", booking2.name, "status")
		self.assertEqual(booking2_status, "Not confirmed")


# Test data records
BOOKING_RESOURCE = {
	"doctype": "Booking Resource",
	"label": "_Test Meeting Room",
	"item_group": "_Test Item Group",
	"simultaneous_bookings_allowed": 2,
}
