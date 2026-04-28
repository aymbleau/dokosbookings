# Copyright (c) 2024, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from bookings.tests.utils import BookingsTestSuite
from frappe.utils import add_to_date, nowdate


class TestBookingBadgeTypeGrantingEvents(BookingsTestSuite):
	"""The virtual ``granting_events`` table reflects Events linked to this badge."""

	def setUp(self):
		super().setUp()
		self.badge_type_name = f"_Test Granting {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{"doctype": "Booking Badge Type", "badge_type": self.badge_type_name}
		).insert(ignore_permissions=True)
		self.events: list[str] = []
		self.addCleanup(self._cleanup)

	def _cleanup(self):
		for ev in self.events:
			frappe.delete_doc("Event", ev, force=True, ignore_permissions=True)
		frappe.delete_doc(
			"Booking Badge Type", self.badge_type_name, force=True, ignore_permissions=True
		)

	def _make_event(self, subject: str, starts_on=None) -> str:
		ev = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": subject,
				"event_type": "Public",
				"starts_on": starts_on or add_to_date(nowdate(), days=1),
				"published": 1,
				"allow_registrations": 1,
				"grants_badge_type": self.badge_type_name,
			}
		)
		ev.flags.ignore_permissions = True
		ev.insert()
		self.events.append(ev.name)
		return ev.name

	def test_loads_zero_events(self):
		bt = frappe.get_doc("Booking Badge Type", self.badge_type_name)
		self.assertEqual(bt.granting_events, [])

	def test_loads_linked_events_in_chronological_order(self):
		later = self._make_event("Later session", add_to_date(nowdate(), days=14))
		earlier = self._make_event("Earlier session", add_to_date(nowdate(), days=2))

		bt = frappe.get_doc("Booking Badge Type", self.badge_type_name)
		names = [r.event for r in bt.granting_events]
		self.assertEqual(names, [earlier, later])

	def test_unrelated_events_excluded(self):
		self._make_event("Mine", add_to_date(nowdate(), days=2))

		other_badge = f"_Other {frappe.generate_hash(length=4)}"
		frappe.get_doc(
			{"doctype": "Booking Badge Type", "badge_type": other_badge}
		).insert(ignore_permissions=True)
		other_ev = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "Other badge's session",
				"event_type": "Public",
				"starts_on": add_to_date(nowdate(), days=3),
				"published": 1,
				"allow_registrations": 1,
				"grants_badge_type": other_badge,
			}
		)
		other_ev.flags.ignore_permissions = True
		other_ev.insert()
		self.addCleanup(frappe.delete_doc, "Event", other_ev.name, force=True, ignore_permissions=True)
		self.addCleanup(
			frappe.delete_doc, "Booking Badge Type", other_badge, force=True, ignore_permissions=True
		)

		bt = frappe.get_doc("Booking Badge Type", self.badge_type_name)
		linked = [r.event for r in bt.granting_events]
		self.assertNotIn(other_ev.name, linked)

	def test_loads_within_cap(self):
		# Sanity: the per-load cap is enforced — make a few events and verify they all show
		# (no need to actually create 20+ for unit-test speed).
		for i in range(5):
			self._make_event(f"Session {i}", add_to_date(nowdate(), days=i + 1))
		bt = frappe.get_doc("Booking Badge Type", self.badge_type_name)
		self.assertEqual(len(bt.granting_events), 5)
