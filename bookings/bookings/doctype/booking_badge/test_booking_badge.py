# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from bookings.bookings.doctype.booking_badge.booking_badge import (
	get_user_badges,
	set_status_for_badges,
)


class TestBookingBadge(IntegrationTestCase):

	def _fresh_badge_type(self):
		name = f"_Test Badge {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Booking Badge Type",
				"badge_type": name,
			}
		).insert(ignore_permissions=True)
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
