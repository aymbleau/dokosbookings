import frappe
from erpnext.controllers.website_list_for_contact import get_customers_suppliers
from webshop.webshop.doctype.website_item.website_item import WebsiteItem

from bookings.bookings.doctype.booking_resource.booking_resource import get_active_contracts_for


class BookingWebsiteItem(WebsiteItem):
	def can_skip_cart(self) -> bool | None:
		if super().can_skip_cart():
			return True

		customers, _ = get_customers_suppliers("Booking Contract", frappe.session.user)
		if not customers:
			return

		resource = frappe.db.get_value("Booking Resource", dict(website_item=self.name))
		if not resource:
			return

		contracts = get_active_contracts_for(resource=resource, customers=customers)
		if contracts:
			return True
