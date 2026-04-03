# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from bookings.tests.utils import BookingsTestSuite
from frappe.utils import add_to_date, getdate


class TestCancelPermission(BookingsTestSuite):
	"""Tests for has_cancel_permission (issue #106).

	Org members should only cancel other members' bookings
	if they have the p_cancel_org_bookings portal permission.
	"""

	CUSTOMER = "_Test Cancel Perm Customer"
	RESOURCE = "_Test Cancel Perm Resource"
	USER_OWNER = "cancel-perm-owner@example.com"
	USER_MEMBER = "cancel-perm-member@example.com"

	def setUp(self):
		super().setUp()
		for email in (self.USER_OWNER, self.USER_MEMBER):
			if not frappe.db.exists("User", email):
				user = frappe.new_doc("User")
				user.email = email
				user.first_name = email.split("@")[0]
				user.user_type = "Website User"
				user.send_welcome_email = False
				user.append("roles", {"role": "Customer"})
				user.insert(ignore_permissions=True)
			elif "Customer" not in frappe.get_roles(email):
				user = frappe.get_doc("User", email)
				user.append("roles", {"role": "Customer"})
				user.save(ignore_permissions=True)

		if not frappe.db.exists("Customer", self.CUSTOMER):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": self.CUSTOMER,
					"customer_group": frappe.db.get_single_value("Selling Settings", "customer_group"),
					"territory": frappe.db.get_single_value("Selling Settings", "territory"),
					"portal_users": [
						{"user": self.USER_OWNER},
						{"user": self.USER_MEMBER},
					],
				}
			).insert(ignore_permissions=True)

		# Required for Booking Resource and Resource Booking insert validation
		booking_settings = frappe.get_single("Booking Settings")
		changed = False
		if not booking_settings.enable_simultaneous_booking:
			booking_settings.enable_simultaneous_booking = 1
			changed = True
		if not booking_settings.minute_uom:
			frappe.new_doc("UOM", uom_name="Minute").insert(ignore_if_duplicate=True)
			booking_settings.minute_uom = "Minute"
			changed = True
		if changed:
			booking_settings.save(ignore_permissions=True)

		if not frappe.db.exists("Item Group", "_Test Cancel Perm Group"):
			frappe.get_doc({"doctype": "Item Group", "item_group_name": "_Test Cancel Perm Group"}).insert(
				ignore_permissions=True
			)

		if not frappe.db.exists("Booking Resource", {"label": self.RESOURCE}):
			frappe.get_doc(
				{
					"doctype": "Booking Resource",
					"label": self.RESOURCE,
					"item_group": "_Test Cancel Perm Group",
					"simultaneous_bookings_allowed": 10,
				}
			).insert(ignore_permissions=True)

		self.resource_name = frappe.db.get_value("Booking Resource", {"label": self.RESOURCE}, "name")
		self.customer_doc = frappe.get_doc("Customer", self.CUSTOMER)
		frappe.db.commit()

	def _make_booking(self, user):
		booking = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": self.resource_name,
				"starts_on": add_to_date(getdate(), days=4, hours=7),
				"ends_on": add_to_date(getdate(), days=4, hours=12),
				"user": user,
				"status": "Confirmed",
				"party_type": "Customer",
				"party_name": self.CUSTOMER,
				"sync_with_google_calendar": False,
			}
		)
		booking.insert(ignore_permissions=True)
		self.addCleanup(booking.delete)
		return booking

	def _make_bpp(self, user, cancel_perm=False):
		# Remove any stale BPP from previous test runs
		for existing in frappe.get_all(
			"Bookings Portal Permission",
			filters={"user": user, "reference_doctype": "Customer", "reference_name": self.CUSTOMER},
			pluck="name",
		):
			frappe.delete_doc("Bookings Portal Permission", existing, ignore_permissions=True, force=True)

		bpp = frappe.new_doc("Bookings Portal Permission")
		bpp.user = user
		bpp.reference_doctype = "Customer"
		bpp.reference_name = self.CUSTOMER
		bpp.p_cancel_org_bookings = int(cancel_perm)
		bpp.p_manage_members = 0
		bpp.p_read_all_invoices = 0
		bpp.p_resources_bookings_allowed = 1
		bpp.insert(ignore_permissions=True)
		self.addCleanup(bpp.delete)
		return bpp

	def _patch_party(self):
		"""Patch ui_get_party to return the test customer (avoids webshop cart dependency)."""
		return patch("bookings.ui.api_handlers.members.ui_get_party", return_value=self.customer_doc)

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"allow_event_cancellation": 1, "cancellation_delay": 0}
	)
	def test_creator_can_always_cancel(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import cancel_appointment

		booking = self._make_booking(self.USER_OWNER)
		frappe.db.savepoint("test_creator_cancel")
		frappe.set_user(self.USER_OWNER)
		try:
			with self._patch_party():
				cancel_appointment(booking.name)
			booking.reload()
			self.assertEqual(booking.status, "Cancelled")
		finally:
			frappe.set_user("Administrator")
			frappe.db.rollback(save_point="test_creator_cancel")

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"allow_event_cancellation": 1, "cancellation_delay": 0}
	)
	def test_org_member_without_permission_cannot_cancel(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import cancel_appointment

		booking = self._make_booking(self.USER_OWNER)
		self._make_bpp(self.USER_MEMBER, cancel_perm=False)
		frappe.db.commit()

		frappe.db.savepoint("test_member_no_perm")
		frappe.set_user(self.USER_MEMBER)
		try:
			with self._patch_party():
				self.assertRaises(frappe.PermissionError, cancel_appointment, booking.name)
		finally:
			frappe.set_user("Administrator")
			frappe.db.rollback(save_point="test_member_no_perm")

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"allow_event_cancellation": 1, "cancellation_delay": 0}
	)
	def test_org_member_with_permission_can_cancel(self):
		from bookings.bookings.doctype.resource_booking.resource_booking import cancel_appointment

		booking = self._make_booking(self.USER_OWNER)
		self._make_bpp(self.USER_MEMBER, cancel_perm=True)
		frappe.db.commit()

		frappe.db.savepoint("test_member_with_perm")
		frappe.set_user(self.USER_MEMBER)
		try:
			with self._patch_party():
				cancel_appointment(booking.name)
			booking.reload()
			self.assertEqual(booking.status, "Cancelled")
		finally:
			frappe.set_user("Administrator")
			frappe.db.rollback(save_point="test_member_with_perm")
