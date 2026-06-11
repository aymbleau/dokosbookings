# Copyright (c) 2024, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Move the multi-company `only_companies` tags from Website Item onto Item.

Multi-company filtering now lives on Item (see booking_settings.get_custom_fields_for_multicompany),
so that it no longer depends on the webshop `Website Item` DocType. This patch copies any existing
tags before webshop is removed.
"""

import frappe


def execute():
	_migrate_cart_settings()

	if not frappe.db.exists("DocType", "Website Item"):
		return

	# Ensure the `only_companies` field exists on Item.
	from bookings.bookings.doctype.booking_settings.booking_settings import (
		multicompany_create_custom_fields,
	)

	multicompany_create_custom_fields(frappe.get_single("Booking Settings"))

	if not frappe.db.has_column("Website Item", "name"):
		return

	# Website Item -> Item, by item_code, copying the Booking Selected Company child rows.
	web_items = frappe.get_all("Website Item", fields=["name", "item_code"])
	for wi in web_items:
		if not wi.item_code or not frappe.db.exists("Item", wi.item_code):
			continue
		tags = frappe.get_all(
			"Booking Selected Company",
			filters={"parent": wi.name, "parenttype": "Website Item", "parentfield": "only_companies"},
			pluck="company",
		)
		if not tags:
			continue
		item = frappe.get_doc("Item", wi.item_code)
		existing = {row.company for row in item.get("only_companies", [])}
		changed = False
		for company in tags:
			if company and company not in existing:
				item.append("only_companies", {"company": company})
				changed = True
		if changed:
			item.save(ignore_permissions=True)


def _migrate_cart_settings():
	"""Copy the cart configuration from Webshop Settings onto Booking Settings (cart_* fields)."""
	if not frappe.db.exists("DocType", "Webshop Settings"):
		return

	mapping = {
		"enabled": "cart_enabled",
		"company": "cart_company",
		"price_list": "cart_price_list",
		"default_customer_group": "cart_default_customer_group",
		"quotation_series": "cart_quotation_series",
		"enable_checkout": "cart_enable_checkout",
		"no_payment_gateway": "cart_no_payment_gateway",
		"allow_items_not_in_stock": "cart_allow_items_not_in_stock",
		"show_price": "cart_show_price",
		"save_quotations_as_draft": "cart_save_quotations_as_draft",
	}
	ws = frappe.get_single("Webshop Settings")
	bs = frappe.get_single("Booking Settings")
	changed = False
	for ws_field, bs_field in mapping.items():
		value = ws.get(ws_field)
		if value not in (None, "") and not bs.get(bs_field):
			bs.set(bs_field, value)
			changed = True
	if changed:
		bs.flags.ignore_mandatory = True
		bs.flags.ignore_permissions = True
		bs.save()
