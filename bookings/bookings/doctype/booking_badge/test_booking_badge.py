# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from bookings.tests.utils import BookingsTestSuite
from frappe.utils import add_days, nowdate

from bookings.bookings.doctype.booking_badge.booking_badge import (
	get_user_badges,
	set_status_for_badges,
)
from bookings.ui.api_handlers.book import check_badges


class TestBookingBadge(BookingsTestSuite):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.created_badge_types = []

	@classmethod
	def tearDownClass(cls):
		for bt in cls.created_badge_types:
			if frappe.db.exists("Booking Badge Type", bt):
				frappe.delete_doc("Booking Badge Type", bt, force=True)
		frappe.db.commit()
		super().tearDownClass()

	def _fresh_badge_type(self):
		name = f"_Test Badge {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": name,
			}
		).insert(ignore_permissions=True)
		self.created_badge_types.append(name)
		return name

	def _create_badge(self, user="Administrator", badge_type=None, expiration_date=None):
		if badge_type is None:
			badge_type = self._fresh_badge_type()
		badge = frappe.get_doc(
			{
				"doctype": "Booking Badge",
				"user": user,
				"badge_type": badge_type,
				"expiration_date": expiration_date,
			}
		)
		badge.insert(ignore_permissions=True)
		return badge

	def test_badge_active_on_submit(self):
		badge = self._create_badge()
		badge.submit()

		self.assertEqual(badge.status, "Active")

	def test_badge_cancelled_on_cancel(self):
		badge = self._create_badge()
		badge.submit()
		badge.cancel()

		self.assertEqual(badge.status, "Cancelled")

	def test_duplicate_active_badge_blocked(self):
		bt = self._fresh_badge_type()
		badge1 = self._create_badge(badge_type=bt)
		badge1.submit()

		badge2 = self._create_badge(badge_type=bt)
		with self.assertRaises(frappe.ValidationError):
			badge2.submit()

	def test_badge_expired_immediately_if_past_date(self):
		badge = self._create_badge(expiration_date=add_days(nowdate(), -1))
		badge.submit()

		self.assertEqual(badge.status, "Expired")

	def test_badge_expiry_scheduler(self):
		badge = self._create_badge(expiration_date=add_days(nowdate(), -1))
		badge.submit()
		# Badge with past expiration is set to Expired on submit,
		# so reset to Active to test the scheduler path
		frappe.db.set_value("Booking Badge", badge.name, "status", "Active")

		set_status_for_badges()

		badge.reload()
		self.assertEqual(badge.status, "Expired")

	def test_get_user_badges_returns_active_only(self):
		active_type = self._fresh_badge_type()
		expired_type = self._fresh_badge_type()

		active = self._create_badge(badge_type=active_type)
		active.submit()

		expired = self._create_badge(
			badge_type=expired_type,
			expiration_date=add_days(nowdate(), -1),
		)
		expired.submit()

		badges = get_user_badges("Administrator")
		self.assertIn(active_type, badges)
		self.assertNotIn(expired_type, badges)


TEST_USER = "test@example.com"


class TestBadgeEnforcement(BookingsTestSuite):
	"""Badge requirements on a Booking Resource block unbadged users from booking."""

	def setUp(self):
		super().setUp()

		self.badge_type_name = f"_Test Badge Enforcement {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": self.badge_type_name,
			}
		).insert(ignore_permissions=True)

		item_group = frappe.db.get_all(
			"Item Group",
			filters={"parent_item_group": ["in", ["", None]]},
			limit=1,
			pluck="name",
		)[0]

		gated_item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_Test Gated Item {frappe.generate_hash(length=6)}",
				"item_group": item_group,
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)

		self.resource = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": gated_item.name,
				"label": gated_item.item_code,
				"item_group": item_group,
				"badges": [{"badge_type": self.badge_type_name}],
			}
		).insert(ignore_permissions=True)

		open_item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_Test Open Item {frappe.generate_hash(length=6)}",
				"item_group": item_group,
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)

		self.open_resource = frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"item": open_item.name,
				"label": open_item.item_code,
				"item_group": item_group,
			}
		).insert(ignore_permissions=True)

	def tearDown(self):
		for resource in (self.open_resource, self.resource):
			frappe.delete_doc("Booking Resource", resource.name, force=True)
		super().tearDown()

	def _act_as_test_user(self):
		frappe.set_user(TEST_USER)
		self.addCleanup(frappe.set_user, "Administrator")

	def _submit_badge(self, **kwargs):
		"""Create, submit, and register cleanup for a Booking Badge."""
		badge = frappe.get_doc({"doctype": "Booking Badge", **kwargs})
		badge.insert(ignore_permissions=True)
		badge.submit()
		# Submitted badges must be cancelled before deletion
		self.addCleanup(badge.delete)
		self.addCleanup(badge.cancel)
		return badge

	def test_blocked_without_badge(self):
		"""User without the required badge cannot book."""
		self._act_as_test_user()

		with self.assertRaises(frappe.ValidationError):
			check_badges(self.resource.website_item)

	def test_blocked_with_expired_badge(self):
		"""Expired badge does not satisfy the requirement."""
		badge = self._submit_badge(
			user=TEST_USER,
			badge_type=self.badge_type_name,
			expiration_date=add_days(nowdate(), -1),
		)
		self.assertEqual(badge.status, "Expired")

		self._act_as_test_user()

		with self.assertRaises(frappe.ValidationError):
			check_badges(self.resource.website_item)

	def test_allowed_with_active_badge(self):
		"""Active submitted badge satisfies the requirement."""
		badge = self._submit_badge(
			user=TEST_USER,
			badge_type=self.badge_type_name,
		)
		self.assertEqual(badge.status, "Active")

		self._act_as_test_user()

		check_badges(self.resource.website_item)

	def test_no_enforcement_without_requirement(self):
		"""Resource with no badge requirements allows any user."""
		self._act_as_test_user()

		check_badges(self.open_resource.website_item)
