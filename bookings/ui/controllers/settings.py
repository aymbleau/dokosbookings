from typing import TYPE_CHECKING

import frappe
import frappe.permissions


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
	return frappe.get_single("Website Settings").as_dict()
