import frappe
from erpnext.controllers.website_list_for_contact import get_customers_suppliers
from webshop.webshop.doctype.website_item.website_item import WebsiteItem

from bookings.bookings.doctype.booking_badge.booking_badge import get_user_badges
from bookings.bookings.doctype.booking_resource.booking_resource import (
	BookingResource,
	get_active_contracts_for,
)


class BookingWebsiteItem(WebsiteItem):
	booking_resource: str | None

	def can_skip_cart(self, **kwargs) -> bool | None:
		if super().can_skip_cart(**kwargs):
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
		context = super().get_context(context)

		if self.booking_resource:
			resource: "BookingResource" = frappe.get_cached_doc("Booking Resource", self.booking_resource)  # type: ignore
			context.booking_resource = resource  # TODO: Remove, this is deprecated
			context.booking_resource_doc = resource

			if necessary_badges := [badge.badge_type for badge in resource.badges]:
				context.booking_resource_badges = {
					badge_type: frappe.db.get_value("Booking Badge Type", badge_type, "badge_image")
					for badge_type in necessary_badges
				}
				user_badges = get_user_badges(frappe.session.user)
				if not set(necessary_badges).issubset(user_badges):
					context.missing_badges = list(set(necessary_badges).difference(user_badges))
					# context.booking_enabled = False
					context.hide_booking_calendar = True

		return context
