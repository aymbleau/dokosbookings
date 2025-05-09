from typing import TYPE_CHECKING

import frappe
import frappe.permissions

from bookings.ui.utils import pick


@frappe.whitelist(allow_guest=True)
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


@frappe.whitelist(allow_guest=True)
def get_website_settings():
	ws = frappe.get_single("Website Settings")
	return pick(ws.as_dict(), {"footer_items", "copyright", "brand_html", "banner_image", "app_name"})


@frappe.whitelist(allow_guest=True)
def get_cart_settings():
	from webshop.webshop.doctype.webshop_settings.webshop_settings import (
		get_shopping_cart_settings as _get_shopping_cart_settings,
	)

	return _get_shopping_cart_settings()


@frappe.whitelist(allow_guest=True)
def get_bookings_portal_settings():
	bps = frappe.get_single("Booking Settings")
	out = pick(bps.as_dict(), {"pubprofiles_enabled", "tickets_enabled", "links", "perm_management_enabled", "orders_enabled", "invoices_enabled", "contracts_enabled"})
	out["event_slots_enabled"] = _can_read_doctype("Event Slot")
	out["documents_enabled"] = bool(frappe.db.get_value("Booking Document Template", dict(published=True)))

	help_category_filters = dict(published=True)
	if frappe.session.user == "Guest":
		help_category_filters["login_required"] = False
	out["kb_enabled"] = bool(frappe.db.get_value("Help Category", filters=help_category_filters))

	out["blog_enabled"] = bool(frappe.db.get_value("Blog Post", filters={"published": 1}))

	return out


@frappe.whitelist(allow_guest=True)
def get_all_settings():
	return {
		"website_theme": get_website_theme(),
		"website_settings": get_website_settings(),
		"cart_settings": get_cart_settings(),
		"bookings_portal_settings": get_bookings_portal_settings(),
	}


def _can_read_doctype(doctype: str):
	if not frappe.permissions.has_permission(doctype):
		return False
	if not frappe.db.exists(doctype, {}):
		return False
	return True
