# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from bookings.tests.utils import BookingsTestSuite


class TestBookingsPortalPermission(BookingsTestSuite):
	"""
	Integration tests for BookingsPortalPermission.
	Use this class for testing interactions between multiple components.
	"""

	CUSTOMER = "_Test BPP Contact Link Customer"
	USER_EMAIL = "bpp-contact-link@example.com"

	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		if not frappe.db.exists("User", cls.USER_EMAIL):
			user = frappe.new_doc("User")
			user.email = cls.USER_EMAIL
			user.first_name = "BPP"
			user.last_name = "Test"
			user.user_type = "Website User"
			user.send_welcome_email = False
			user.append("roles", {"role": "Customer"})
			user.insert(ignore_permissions=True)

		if not frappe.db.exists("Customer", cls.CUSTOMER):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": cls.CUSTOMER,
					"customer_group": frappe.db.get_single_value("Selling Settings", "customer_group"),
					"territory": frappe.db.get_single_value("Selling Settings", "territory"),
				}
			).insert(ignore_permissions=True)

		# Booking Resource setup (needed for the end-to-end booking test)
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

		if not frappe.db.exists("Item Group", ITEM_GROUP):
			frappe.get_doc({"doctype": "Item Group", "item_group_name": ITEM_GROUP}).insert(
				ignore_permissions=True
			)

		if not frappe.db.exists("Booking Resource", {"label": RESOURCE_LABEL}):
			frappe.get_doc(
				{
					"doctype": "Booking Resource",
					"label": RESOURCE_LABEL,
					"item_group": ITEM_GROUP,
					"simultaneous_bookings_allowed": 10,
				}
			).insert(ignore_permissions=True)

		cls.resource_name = frappe.db.get_value("Booking Resource", {"label": RESOURCE_LABEL}, "name")

	def _cleanup_contact_and_bpp(self):
		"""Remove Contact and BPP created during the test."""
		for bpp in frappe.get_all(
			"Bookings Portal Permission",
			filters={"user": self.USER_EMAIL, "reference_name": self.CUSTOMER},
			pluck="name",
		):
			frappe.delete_doc("Bookings Portal Permission", bpp, ignore_permissions=True, force=True)

		contact_name = frappe.db.get_value("Contact", {"user": self.USER_EMAIL})
		if contact_name:
			frappe.delete_doc("Contact", contact_name, ignore_permissions=True, force=True)

	def _create_bpp(self):
		bpp = frappe.new_doc("Bookings Portal Permission")
		bpp.user = self.USER_EMAIL
		bpp.reference_doctype = "Customer"
		bpp.reference_name = self.CUSTOMER
		bpp.p_resources_bookings_allowed = 1
		bpp.insert(ignore_permissions=True)
		return bpp

	def _get_customer_links(self, contact):
		return [
			link for link in contact.links
			if link.link_doctype == "Customer" and link.link_name == self.CUSTOMER
		]

	def test_after_insert_creates_contact_with_dynamic_link(self):
		"""When a BPP is created, a Contact linked to the Customer must exist."""
		self._cleanup_contact_and_bpp()
		self.addCleanup(self._cleanup_contact_and_bpp)

		self._create_bpp()

		contact_name = frappe.db.get_value("Contact", {"user": self.USER_EMAIL})
		self.assertTrue(contact_name, "Contact should be created for the portal user")

		contact = frappe.get_doc("Contact", contact_name)
		self.assertEqual(len(self._get_customer_links(contact)), 1, "Contact should have exactly one dynamic link to the Customer")

	def test_existing_contact_gets_dynamic_link(self):
		"""If a Contact already exists for the user but lacks the dynamic link, it should be added."""
		self._cleanup_contact_and_bpp()
		self.addCleanup(self._cleanup_contact_and_bpp)

		contact = frappe.new_doc("Contact")
		contact.first_name = "BPP"
		contact.last_name = "Test"
		contact.user = self.USER_EMAIL
		contact.add_email(self.USER_EMAIL, is_primary=True)
		contact.insert(ignore_permissions=True)

		self._create_bpp()

		contact.reload()
		self.assertEqual(len(self._get_customer_links(contact)), 1, "Existing Contact should gain a dynamic link to the Customer")

	def test_no_duplicate_dynamic_link(self):
		"""If the Contact already has the dynamic link, inserting a BPP should not duplicate it."""
		self._cleanup_contact_and_bpp()
		self.addCleanup(self._cleanup_contact_and_bpp)

		contact = frappe.new_doc("Contact")
		contact.first_name = "BPP"
		contact.last_name = "Test"
		contact.user = self.USER_EMAIL
		contact.add_email(self.USER_EMAIL, is_primary=True)
		contact.append("links", {"link_doctype": "Customer", "link_name": self.CUSTOMER})
		contact.insert(ignore_permissions=True)

		self._create_bpp()

		contact.reload()
		self.assertEqual(len(self._get_customer_links(contact)), 1, "Should not duplicate the dynamic link")

	def test_get_corresponding_party_returns_customer(self):
		"""After portal invite, get_corresponding_party should resolve the user's Customer."""
		from bookings.bookings.doctype.resource_booking.resource_booking import get_corresponding_party

		self._cleanup_contact_and_bpp()
		self.addCleanup(self._cleanup_contact_and_bpp)

		self._create_bpp()

		party_type, party_name = get_corresponding_party(self.USER_EMAIL)
		self.assertEqual(party_type, "Customer")
		self.assertEqual(party_name, self.CUSTOMER)

	def test_portal_invited_user_can_create_booking(self):
		"""A portal-invited user's Resource Booking auto-resolves party_type/party_name.

		Without the Contact→Customer dynamic link, get_corresponding_party() (called in
		before_validate) cannot resolve the user's Customer, leaving party_type/party_name
		empty. This test fails without the fix.
		"""
		self._cleanup_contact_and_bpp()
		self.addCleanup(self._cleanup_contact_and_bpp)

		self._create_bpp()

		booking = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"booking_resource": self.resource_name,
				"starts_on": add_to_date(getdate(), days=7, hours=9),
				"ends_on": add_to_date(getdate(), days=7, hours=10),
				"user": self.USER_EMAIL,
				"status": "Not confirmed",
				"sync_with_google_calendar": False,
			}
		)
		booking.insert(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("Resource Booking", {"name": booking.name}))

		self.assertEqual(booking.party_type, "Customer")
		self.assertEqual(booking.party_name, self.CUSTOMER)
