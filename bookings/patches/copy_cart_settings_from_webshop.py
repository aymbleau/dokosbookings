# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Carry every cart setting Webshop Settings shares with Booking Settings over to Booking Settings.

`migrate_multicompany_tags_to_item` copied only the fields Booking Settings had at the time, so
settings added since — the coupon code field among them — were lost on sites that used the webshop
cart. Values already set on Booking Settings win: an administrator may have changed them since.
"""

import frappe

from bookings.bookings.shopping_cart.settings import CART_FIELD_MAP
from bookings.patches.copy_cart_modes_of_payment_from_webshop import execute as copy_modes_of_payment


def execute():
	webshop_values = get_webshop_values(list(CART_FIELD_MAP))
	for webshop_field, booking_field in CART_FIELD_MAP.items():
		value = webshop_values.get(webshop_field)
		if value in (None, "") or frappe.db.get_single_value("Booking Settings", booking_field):
			continue
		frappe.db.set_single_value("Booking Settings", booking_field, value)

	copy_modes_of_payment()


def get_webshop_values(fields):
	"""Read the stored values directly: the Webshop Settings controller may be gone with the webshop app."""
	singles = frappe.qb.DocType("Singles")
	rows = (
		frappe.qb.from_(singles)
		.select(singles.field, singles.value)
		.where((singles.doctype == "Webshop Settings") & singles.field.isin(fields))
		.run()
	)
	return dict(rows)
