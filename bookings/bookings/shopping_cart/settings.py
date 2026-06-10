# Copyright (c) 2024, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Bookings-owned shopping cart settings accessor.

This replaces the dependency on
``webshop.webshop.doctype.webshop_settings.webshop_settings.get_shopping_cart_settings``.

For now the underlying configuration still lives in the ``Webshop Settings`` single
(referenced as a DocType, not imported as a Python module) until the settings are fully
migrated onto ``Booking Settings``. The multi-company overrides — previously wired into
webshop through the ``override_webshop_settings`` hook — now live here, natively in bookings.
"""

import frappe


def get_cart_settings():
	"""Return the cart settings, with bookings multi-company overrides applied."""
	cart_settings = frappe.get_cached_doc("Webshop Settings")

	if overrides := get_shopping_cart_overrides():
		return overrides

	return cart_settings


# Drop-in alias for the former webshop function name, to ease migration of call sites.
get_shopping_cart_settings = get_cart_settings


@frappe.whitelist(allow_guest=True)
def is_cart_enabled():
	return get_cart_settings().enabled


def get_shopping_cart_overrides(company=None):
	"""Return company-specific cart settings when bookings multi-company mode is enabled.

	Ported from ``webshop.webshop.overrides.get_shopping_cart_overrides``; multi-company is
	a bookings concern and already keys off ``Booking Settings``.
	"""
	if not frappe.db.exists("DocType", "Booking Settings"):
		return

	cached = frappe.cache.get_value(
		"booking_settings_enable_multi_companies",
		generator=lambda: frappe.db.get_single_value("Booking Settings", "enable_multi_companies"),
	)
	if not cached:
		return

	if not hasattr(frappe, "request"):
		return  # not called from a request

	booking_settings = frappe.get_single("Booking Settings")
	if not booking_settings.get("enable_multi_companies"):
		return  # multi-company support is disabled

	company = company or booking_settings.multicompany_get_current_company()
	if not company:
		return  # outside of a valid multi-company context

	return _get_shopping_cart_overrides_cached(company)


def _get_shopping_cart_overrides_cached(company):
	assert company, "invalid arguments: do not use this function directly"
	booking_settings = frappe.get_cached_doc("Booking Settings")
	cart_settings = frappe.get_cached_doc("Webshop Settings")

	# Find the overrides for the company
	overrides = None
	for o in booking_settings.get("cart_settings_overrides", []):
		if o.get("company") == company:
			overrides = o
			break
	if not overrides:
		return

	cart_settings = cart_settings.as_dict()

	# Fetch the names of the fields to override from the Booking Cart Settings child table
	fields: set[str] = {df.fieldname for df in frappe.get_meta("Booking Cart Settings").fields}
	fields.difference_update({"_label"})

	for fieldname in fields:
		if value := overrides.get(fieldname):
			cart_settings["_" + fieldname + "__original"] = cart_settings.get(fieldname)
			cart_settings[fieldname] = value

	cart_settings["_was_overridden_by_multicompany_mode"] = True
	return frappe._dict(cart_settings)
