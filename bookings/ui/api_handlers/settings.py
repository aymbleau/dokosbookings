from typing import TYPE_CHECKING

import frappe
import frappe.permissions
from frappe.utils import get_start_of_week_index

from bookings.bookings.utils import multicompany
from bookings.ui.utils import pick


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_website_theme():
	from frappe.website.doctype.website_theme.website_theme import WebsiteTheme, get_active_theme

	th: "WebsiteTheme" = get_active_theme()  # type: ignore
	if not th:
		return {}

	def _color(name: str | None):
		if name:
			return frappe.db.get_value("Color", name, "color")

	return {
		"background_color": _color(th.background_color),
		"light_color": _color(th.light_color),
		"primary_color": _color(th.primary_color),
		"sidebar_color": _color(th.sidebar_color),
		"text_color": _color(th.text_color),
		"button_gradients": th.button_gradients,
		"button_rounded_corners": th.button_rounded_corners,
		"button_shadows": th.button_shadows,
		"dark_color": th.dark_color,
		"font_properties": th.font_properties,
		"font_size": th.font_size,
		"google_font": th.google_font,
	}


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_website_settings():
	ws = frappe.get_single("Website Settings")
	return pick(ws.as_dict(), {"footer_items", "copyright", "brand_html", "banner_image", "app_name"})


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_cart_settings():
	from bookings.bookings.shopping_cart.settings import (
		get_shopping_cart_settings as _get_shopping_cart_settings,
	)

	return _get_shopping_cart_settings()


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_bookings_portal_settings():
	bps = frappe.get_single("Booking Settings")
	out = pick(
		bps.as_dict(),
		{
			"pubprofiles_enabled",
			"tickets_enabled",
			"links",
			"perm_management_enabled",
			"enable_creation_guide",
			"orders_enabled",
			"invoices_enabled",
			"contracts_enabled",
			"allow_subscription_cancellation",
			"planning_login_required",
		},
	)
	if frappe.session.user == "Guest" and not bps.get("pubprofiles_allow_guest"):
		out["pubprofiles_enabled"] = False
	out["event_slots_enabled"] = _can_read_doctype("Event Slot")
	out["documents_enabled"] = bool(frappe.db.get_value("Booking Document Template", dict(published=True)))

	help_category_filters = dict(published=True)
	if frappe.session.user == "Guest":
		help_category_filters["login_required"] = False
	out["kb_enabled"] = bool(frappe.db.get_value("Help Category", filters=help_category_filters))

	out["blog_enabled"] = bool(frappe.db.get_value("Blog Post", filters={"published": 1}))

	out["blog_title"] = frappe.get_single_value("Blog Settings", "blog_title") or "Blog"

	out["multicompany"] = multicompany.get_portal_context()

	return out


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_all_settings():
	return {
		"website_theme": get_website_theme(),
		"website_settings": get_website_settings(),
		"cart_settings": get_cart_settings(),
		"bookings_portal_settings": get_bookings_portal_settings(),
		"booking_settings": get_booking_settings(),
		"enabled_features": get_enabled_features(),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def select_venue(venue: str):
	"""Choose the venue, and so the company that invoices the bookings (stored in cookies)."""
	multicompany.select_venue(venue)
	return get_all_settings()


def _can_read_doctype(doctype: str):
	if not frappe.permissions.has_permission(doctype):
		return False
	if not frappe.db.exists(doctype, {}):
		return False
	return True


def get_booking_settings():
	bs = frappe.get_single("Booking Settings")
	out = pick(
		bs.as_dict(),
		{
			"refund_credit",
			"fixed_calendar_weeks",
			"portal_booking_confirmation_mode",
			"cart_show_coupon_code",
		},
	)
	# Index of the first day of the week (0 = Sunday … 6 = Saturday), matching both
	# Frappe's Weekday enum and the front-end date picker's `week-start` convention.
	out["first_day_of_week"] = get_start_of_week_index()
	return out


def get_enabled_features():
	enabled: set[str] = set()

	if frappe.db.exists("Blog Post", {"published": 1}):
		enabled.add("blog")

	if frappe.db.exists("Help Article", {"published": 1}):
		enabled.add("knowledge-base")

	if frappe.db.exists("Event", {"published": 1}):
		enabled.add("events")

	if frappe.db.exists("Booking Credit Type", {"disabled": 0}):
		enabled.add("credits")

	if frappe.db.exists("Booking Contract Type", {"disabled": 0}) and frappe.get_single_value(
		"Booking Settings", "contracts_enabled"
	):
		enabled.add("contracts")

	if frappe.db.exists("Booking Resource", {"published": 1}):
		enabled.add("bookings")

	return {k: True for k in enabled}
