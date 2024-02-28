import frappe
from frappe.utils import nowdate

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

	def get_context(self, context):
		context = super(BookingWebsiteItem, self).get_context(context)

		if resource := frappe.db.get_value("Booking Resource", dict(website_item=self.name)):
			resource_doc = frappe.get_cached_doc("Booking Resource", resource)
			if necessary_badges := [badge.badge_type for badge in resource_doc.badges]:
				context.booking_resource_badges = {
					badge_type: frappe.db.get_value("Booking Badge Type", badge_type, "badge_image") for badge_type in necessary_badges
				}
				user_badges = get_user_badges(frappe.session.user)
				if not set(necessary_badges).issubset(user_badges):
					context.missing_badges = list(set(necessary_badges).difference(user_badges))
					context.booking_enabled = False

		return context


def get_user_badges(user):
	return frappe.get_all("Booking Badge", filters={
		"user": user,
		"ifnull(expiration_date, '9999-12-31')": (">=", nowdate())
	}, pluck="badge_type")