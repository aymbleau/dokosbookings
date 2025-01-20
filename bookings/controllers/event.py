from typing import TYPE_CHECKING

import frappe

if TYPE_CHECKING:
	from erpnext.stock.doctype.item.item import Item
	from frappe.desk.doctype.event.event import Event
	from webshop.webshop.doctype.website_item.website_item import WebsiteItem


def on_event_update(doc: "Event", *args, **kwargs):
	from webshop.webshop.doctype.website_item.website_item import make_website_item

	# Automatically publish Website Item for registration item
	if doc.published and (item_code := doc.registration_item_code):
		if not frappe.db.exists("Website Item", {"item_code": item_code}):
			item: "Item" = frappe.get_cached_doc("Item", item_code)  # type: ignore
			make_website_item(item)

			web_item: "WebsiteItem" = frappe.get_cached_doc(
				"Website Item",
				frappe.db.exists("Website Item", {"item_code": item_code}),
			)  # type: ignore

			web_item.published = False
			web_item.save()
