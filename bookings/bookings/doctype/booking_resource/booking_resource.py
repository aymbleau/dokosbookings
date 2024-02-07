# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe.model.document import Document
from frappe.utils.nestedset import get_root_of

from bookings.bookings.utils.pricing import BookingResourcePricingHandler

if TYPE_CHECKING:
	from erpnext.stock.doctype.item.item import Item
	from webshop.webshop.doctype.website_item.website_item import WebsiteItem


class BookingResource(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_services.booking_services import BookingServices

		disabled: DF.Check
		hide_calendar_from_guests: DF.Check
		html_description: DF.TextEditor | None
		image: DF.AttachImage | None
		item: DF.Link | None
		label: DF.Data
		new_prices: DF.JSON | None
		published: DF.Check
		route: DF.SmallText | None
		schedule: DF.Link | None
		services: DF.Table[BookingServices]
		simultaneous_bookings_allowed: DF.Int
		slideshow: DF.Link | None
		website_item: DF.Link | None
	# end: auto-generated types

	def onload(self):
		self.set_onload("current_prices", self.get_prices_from_db())

	def validate(self):
		if frappe.cint(self.simultaneous_bookings_allowed) > 1:
			if not frappe.db.get_single_value("Venue Settings", "enable_simultaneous_booking"):
				frappe.throw(frappe._("Please enable simultaneous item bookings in Venue Settings."))

		if self.disabled:
			self.published = 0

		self.sync_item()
		self.sync_website_item()
		self.sync_item_prices()

	def on_update(self):
		if webitem_doc := self.get_website_item_doc():
			webitem_doc.db_set("booking_resource", self.name)

	def on_trash(self):
		if item_doc := self.get_item_doc():
			item_doc.db_set("disabled", 1)
		if webitem_doc := self.get_website_item_doc():
			webitem_doc.db_set("booking_resource", "")  # Unlink
			webitem_doc.db_set("published", 0)

	def sync_item(self):
		item_doc = self.get_item_doc()
		item_doc.update(
			{
				# "description": self.html_description,
				"disabled": self.disabled,
				"enable_item_booking": 1,
				"image": self.image,
				"is_sales_item": 1,
				"is_stock_item": 0,
				"item_name": self.label,
				"sales_uom": self.bookings_get_default_uom(),
				"simultaneous_bookings_allowed": self.simultaneous_bookings_allowed,
				"stock_uom": self.bookings_get_default_uom(),
				"uoms": [],
			}
		)
		if taxes := self.bookings_get_item_taxes():
			item_doc.taxes = taxes
		item_doc.save()
		self.item = item_doc.name

	def sync_website_item(self):
		webitem_doc = self.get_website_item_doc()
		webitem_doc.update(
			{
				"enable_item_booking": 1,
				"enabled_booking_uom": self.bookings_get_uoms_multiselect(),
				"website_image": self.image,
				"is_recurring_item": 0,
				"item_code": self.item,
				"published": self.published,
				"slideshow": self.slideshow,
				"web_item_name": self.label,
				"hide_calendar_from_guests": self.hide_calendar_from_guests,
				# "web_long_description": self.html_description,
			}
		)
		if self.route:
			webitem_doc.route = self.route
		webitem_doc.save()
		self.website_item = webitem_doc.name
		self.route = webitem_doc.route

	def get_item_doc(self) -> "Item":
		if self.item:
			return frappe.get_doc("Item", self.item)
		else:
			item_doc = frappe.new_doc("Item")
			item_doc.item_code = f"{self.label} ({frappe._('Bookings')})"
			# TODO: Automatically set a hierarchy based on resource groups?
			default_item_group = frappe.db.get_single_value("Stock Settings", "item_group") or get_root_of(
				"Item Group"
			)
			item_doc.item_group = default_item_group
			return item_doc

	def get_website_item_doc(self) -> "WebsiteItem":
		if self.website_item:
			return frappe.get_doc("Website Item", self.website_item)
		else:
			return frappe.new_doc("Website Item")

	def bookings_get_uoms_multiselect(self):
		return [{"uom": uom_name} for uom_name in self.bookings_get_uoms()]

	def bookings_get_uoms(self) -> list[str]:
		new_prices = self.get_new_prices_from_form()
		if not new_prices and isinstance(new_prices, list):
			# Empty list = Intent to remove all prices
			return []
		elif new_prices:
			return [d.uom for d in new_prices]
		elif current_prices := self.get_prices_from_db():
			return [d.uom for d in current_prices]
		return []

	def bookings_get_default_uom(self):
		if uoms := self.bookings_get_uoms():
			return uoms[0]
		else:
			return str(frappe.db.get_single_value("Venue Settings", "minute_uom"))

	def bookings_get_item_taxes(self):
		return None  # TODO: Handle item-based taxes
		# return [{"tax_category": "", "item_tax_template": "..."}]

	def get_new_prices_from_form(self):
		if isinstance(self.new_prices, (str, list)):
			try:
				out = frappe.parse_json(self.new_prices)
				if isinstance(out, list):
					return [frappe._dict(price) for price in out]
			except ValueError:
				raise

	def get_prices_from_db(self):
		if doc := self.get_latest():
			doc: "BookingResource"
			return doc.bookings_load_prices()
		return None

	def bookings_load_prices(self):
		return BookingResourcePricingHandler.list_item_prices(
			[
				("", "item", "=", self.item),
				("", "parent", "=", self.name),
				("", "parenttype", "=", self.doctype),
				("", "parentfield", "=", "prices"),
			]
		)

	def sync_item_prices(self):
		new_prices = self.get_new_prices_from_form()
		self.new_prices = None  # Clear the field
		if new_prices is None:
			return  # Nothing to sync

		old_prices = self.get_prices_from_db() or []
		removed = set(d.uom for d in old_prices) - set(d.uom for d in new_prices)

		for doc in old_prices:
			if doc.uom in removed:
				doc.item = self.item
				BookingResourcePricingHandler.delete_item_price(doc)

		for doc in new_prices:
			doc.item = self.item
			BookingResourcePricingHandler.create_or_update_item_price(doc)

	def render_services(self):
		# First, collect all the services
		service_names = [row.service for row in self.services]
		fields = ["label", "icon", "description"]
		service_specs = frappe.get_all(
			"Booking Service",
			filters={"name": ("in", service_names)},
			fields=fields,
			order_by="label",
		)
		return service_specs
