# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Copy the authorized modes of payment of the cart from Webshop Settings to Booking Settings.

`migrate_multicompany_tags_to_item` moved the cart settings to Booking Settings, but Booking Settings
had no table for the authorized modes of payment. The portal cart then never redirected to payment.
"""

import frappe


def execute():
	if frappe.get_all(
		"Modes of Payment",
		filters={"parenttype": "Booking Settings", "parentfield": "cart_authorized_modes_of_payment"},
		limit=1,
	):
		return

	modes = get_webshop_modes_of_payment()
	if not modes:
		return

	settings = frappe.get_single("Booking Settings")
	for mode in modes:
		settings.append("cart_authorized_modes_of_payment", {"mode_of_payment": mode})

	settings.flags.ignore_mandatory = True
	settings.flags.ignore_permissions = True
	settings.save()


def get_webshop_modes_of_payment():
	"""Read the rows directly: the Webshop Settings controller may be gone with the webshop app."""
	modes = frappe.get_all(
		"Modes of Payment",
		filters={"parenttype": "Webshop Settings", "parentfield": "authorized_modes_of_payment"},
		order_by="idx asc",
		pluck="mode_of_payment",
	)
	existing = (
		set(frappe.get_all("Mode of Payment", filters={"name": ("in", modes)}, pluck="name"))
		if modes
		else set()
	)
	return list(dict.fromkeys(mode for mode in modes if mode in existing))
