# Copyright (c) 2024, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Bookings-owned product price / stock info.

Ported from ``webshop.webshop.shopping_cart.product_info`` so bookings no longer imports
webshop, and decoupled from the ``Website Item`` DocType (stock/warehouse resolved from the
Item and its defaults).
"""

import frappe
from erpnext.utilities.product import get_price

from bookings.bookings.shopping_cart.cart import (
	_get_cart_quotation,
	_set_price_list,
	get_party,
	get_shopping_cart_settings,
	get_web_item_qty_in_stock,
)


@frappe.whitelist(allow_guest=True)
def get_product_info_for_website(item_code, skip_quotation_creation=False):
	"""get product price / stock info for website"""

	cart_settings = get_shopping_cart_settings()
	if not cart_settings.enabled:
		# return settings even if cart is disabled
		return frappe._dict({"product_info": {}, "cart_settings": cart_settings})

	cart_quotation = frappe._dict()
	if not skip_quotation_creation:
		cart_quotation = _get_cart_quotation()

	selling_price_list = (
		cart_quotation.get("selling_price_list") if cart_quotation else _set_price_list(cart_settings, None)
	)

	item_info = frappe.db.get_value(
		"Item",
		item_code,
		("stock_uom", "sales_uom"),
		as_dict=True,
	)

	price = {}
	price_per_uom = {}
	credits_per_uom = {}
	if cart_settings.show_price:
		is_guest = frappe.session.user == "Guest"
		party = get_party()
		# Show Price if logged in.
		# If not logged in, check if price is hidden for guest.
		if not is_guest or not cart_settings.hide_price_for_guest:
			base_uom = item_info.get("sales_uom") or item_info.get("stock_uom")
			price = get_price(
				item_code,
				selling_price_list,
				cart_settings.default_customer_group,
				cart_settings.company,
				uom=(base_uom),
				party=party,
			)

	stock_status = None

	if cart_settings.show_stock_availability:
		stock_status = get_web_item_qty_in_stock(item_code, "website_warehouse")

	product_info = {
		"price": price,
		"qty": 0,
		"uom": item_info.get("stock_uom"),
		"sales_uom": item_info.get("sales_uom") or item_info.get("stock_uom"),
		"price_per_uom": price_per_uom,
		"credits_per_uom": credits_per_uom,
	}

	if stock_status:
		if stock_status.on_backorder:
			product_info["on_backorder"] = True
		else:
			product_info["stock_qty"] = stock_status.stock_qty
			product_info["in_stock"] = (
				stock_status.in_stock
				if stock_status.is_stock_item
				else get_non_stock_item_status(item_code, "website_warehouse")
			)
			product_info["show_stock_qty"] = cart_settings.show_quantity_in_website

	if product_info["price"]:
		if frappe.session.user != "Guest":
			item = cart_quotation.get({"item_code": item_code}) if cart_quotation else None
			if item:
				product_info["qty"] = item[0].qty

	return frappe._dict({"product_info": product_info, "cart_settings": cart_settings})


def set_product_info_for_website(item):
	"""set product price uom for website"""
	product_info = get_product_info_for_website(item.item_code, skip_quotation_creation=True).get(
		"product_info"
	)

	if product_info:
		item.update(product_info)
		item["stock_uom"] = product_info.get("uom")
		item["sales_uom"] = product_info.get("sales_uom")
		if product_info.get("price"):
			item["price_stock_uom"] = product_info.get("price").get("formatted_price")
			item["price_sales_uom"] = product_info.get("price").get("formatted_price_sales_uom")
		else:
			item["price_stock_uom"] = ""
			item["price_sales_uom"] = ""


def get_non_stock_item_status(item_code, item_warehouse_field):
	# if item is a product bundle, check if its bundle items are in stock
	if frappe.db.exists("Product Bundle", item_code):
		items = frappe.get_doc("Product Bundle", item_code).get_all_children()
		bundle_warehouse = frappe.db.get_value("Item Default", {"parent": item_code}, "default_warehouse")
		return all(
			get_web_item_qty_in_stock(d.item_code, item_warehouse_field, bundle_warehouse).in_stock
			for d in items
		)
	else:
		return 1
