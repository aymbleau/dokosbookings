# Copyright (c) 2024, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Bookings-owned shopping cart settings.

Replaces the dependency on webshop's ``Webshop Settings``: the cart configuration now lives on
``Booking Settings`` (``cart_*`` fields), and the multi-company per-company overrides live on its
``cart_settings_overrides`` child table.
"""

import frappe

# Maps the cart-settings keys the cart engine reads -> Booking Settings fieldnames.
CART_FIELD_MAP = {
	"enabled": "cart_enabled",
	"company": "cart_company",
	"price_list": "cart_price_list",
	"default_customer_group": "cart_default_customer_group",
	"quotation_series": "cart_quotation_series",
	"enable_checkout": "cart_enable_checkout",
	"no_payment_gateway": "cart_no_payment_gateway",
	"allow_items_not_in_stock": "cart_allow_items_not_in_stock",
	"show_price": "cart_show_price",
	"show_apply_coupon_code_in_website": "cart_show_coupon_code",
	"save_quotations_as_draft": "cart_save_quotations_as_draft",
	"price_display_suffix_custom": "cart_price_display_suffix",
}


def get_cart_settings():
	"""Return the cart settings as a frappe._dict, with multi-company overrides applied."""
	booking_settings = frappe.get_cached_doc("Booking Settings")

	settings = frappe._dict({key: booking_settings.get(field) for key, field in CART_FIELD_MAP.items()})
	settings.quotation_series = settings.quotation_series or "QTN-CART-"
	settings.authorized_modes_of_payment = [
		row.mode_of_payment for row in booking_settings.get("cart_authorized_modes_of_payment") or []
	]
	# Fields the cart engine may read but which bookings does not expose yet.
	settings.hide_price_for_guest = 0
	settings.show_stock_availability = 0
	settings.show_quantity_in_website = 0
	settings.custom_address_form = []
	settings.custom_cart_blocks = []

	if overrides := get_company_overrides(booking_settings):
		settings.update(overrides)

	return settings


# Drop-in alias for the former webshop function name, to ease migration of call sites.
get_shopping_cart_settings = get_cart_settings


@frappe.whitelist(allow_guest=True)
def is_cart_enabled():
	return get_cart_settings().enabled


def get_company_overrides(booking_settings=None, company=None):
	"""Return per-company cart overrides when bookings multi-company mode is active."""
	if not booking_settings:
		booking_settings = frappe.get_cached_doc("Booking Settings")

	cached = frappe.cache.get_value(
		"booking_settings_enable_multi_companies",
		generator=lambda: frappe.db.get_single_value("Booking Settings", "enable_multi_companies"),
	)
	if not cached:
		return

	if not hasattr(frappe, "request"):
		return  # not called from a request

	if not booking_settings.get("enable_multi_companies"):
		return

	company = company or booking_settings.multicompany_get_current_company()
	if not company:
		return

	overrides = None
	for row in booking_settings.get("cart_settings_overrides") or []:
		if row.get("company") == company:
			overrides = row
			break
	if not overrides:
		return

	# Override the base with the per-company values (company + the Booking Cart Settings fields).
	result = frappe._dict({"company": company})
	for fieldname in ("price_list", "default_customer_group", "quotation_series"):
		if value := overrides.get(fieldname):
			result[fieldname] = value
	result["_was_overridden_by_multicompany_mode"] = True
	return result
