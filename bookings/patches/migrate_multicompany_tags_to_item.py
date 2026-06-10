# Copyright (c) 2024, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Move the multi-company `only_companies` tags from Website Item onto Item.

Multi-company filtering now lives on Item (see booking_settings.get_custom_fields_for_multicompany),
so that it no longer depends on the webshop `Website Item` DocType. This patch copies any existing
tags before webshop is removed.
"""

import frappe


def execute():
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
