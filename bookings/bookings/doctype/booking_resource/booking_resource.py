# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe.utils.data import squoted
from frappe.website.website_generator import WebsiteGenerator

from bookings.bookings.utils.pricing import BookingResourcePricingHandler, get_default_price_list
from bookings.bookings.utils.web_prices import get_website_prices, validate_uoms

if TYPE_CHECKING:
	from erpnext.stock.doctype.item.item import Item


def get_default_item_group() -> str:
	if ig := frappe.db.get_single_value("Stock Settings", "item_group"):
		return str(ig)


class BookingResource(WebsiteGenerator):
	# The public resource route redirects to the bookings-ui SPA (the canonical UI).
	website = frappe._dict(
		page_title_field="label",
		condition_field="published",
	)

	def get_context(self, context):
		# Server-rendered resource pages are owned by the bookings-ui SPA.
		frappe.local.flags.redirect_location = f"/bookings-ui/resource/{squoted(self.route)}"
		raise frappe.Redirect

	def autoname(self):
		# Preserve the doctype's `format:{label}` naming. WebsiteGenerator would otherwise
		# name the document after its route slug.
		if self.label:
			self.name = self.label.strip()

	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_resource_badges.booking_resource_badges import (
			BookingResourceBadges,
		)
		from bookings.bookings.doctype.booking_resource_custom_form_field.booking_resource_custom_form_field import (
			BookingResourceCustomFormField,
		)
		from bookings.bookings.doctype.booking_resource_linked_resource.booking_resource_linked_resource import (
			BookingResourceLinkedResource,
		)
		from bookings.bookings.doctype.booking_resource_pricing.booking_resource_pricing import (
			BookingResourcePricing,
		)
		from bookings.bookings.doctype.booking_services.booking_services import BookingServices

		badges: DF.Table[BookingResourceBadges]
		calendar_color: DF.Color | None
		calendar_display: DF.Literal[
			"Show calendar", "Only show calendar to logged in users", "Do not show calendar"
		]
		custom_fields: DF.Table[BookingResourceCustomFormField]
		description: DF.TextEditor | None
		disabled: DF.Check
		google_calendar: DF.Link | None
		group: DF.Link | None
		html_description: DF.TextEditor | None
		image: DF.AttachImage | None
		item: DF.Link | None
		item_group: DF.Link
		label: DF.Data
		linked_resources: DF.Table[BookingResourceLinkedResource]
		prices: DF.Table[BookingResourcePricing]
		published: DF.Check
		route: DF.SmallText | None
		sales_uom: DF.Link | None
		services: DF.Table[BookingServices]
		simultaneous_bookings_allowed: DF.Int
		slideshow: DF.Link | None
		venue: DF.Link | None
		website_item: DF.Link | None
	# end: auto-generated types

	@staticmethod
	def pricing_unique_key(pricing: "BookingResourcePricing") -> tuple:
		return (pricing.uom, pricing.price_list)

	@property
	def sales_uom(self):
		if self.prices:
			return self.prices[0].uom
		return ""

	def validate(self):
		if self.disabled:
			self.published = 0
		else:
			self.bookings_validate_and_show_messages()

		if not self.simultaneous_bookings_allowed:
			self.simultaneous_bookings_allowed = 1

		self.validate_linked_resources()

		for p in self.prices:
			p.price_list = p.price_list or get_default_price_list()

		# Order of operations is important here
		self.sync_item()
		self.ensure_route()
		self.sync_item_prices()
		self.validate_route()  # After ensure_route
		self.validate_uoms()

	def ensure_route(self):
		"""Generate a unique route from the label when none is set (replaces Website Item sync).

		Different labels can scrub to the same slug, so de-duplicate by appending a counter.
		"""
		if not self.route:
			from frappe.website.utils import cleanup_page_name

			base = cleanup_page_name(self.label) or "booking-resource"
			route = base
			i = 1
			while frappe.db.exists("Booking Resource", {"name": ("!=", self.name), "route": route}):
				i += 1
				route = f"{base}-{i}"
			self.route = route

	def validate_uoms(self):
		if frappe.flags.no_uom_validation:
			return

		validate_uoms(self)

	def validate_route(self):
		if self.route and frappe.db.exists(
			"Booking Resource", {"name": ("!=", self.name), "route": ("=", self.route)}
		):
			frappe.throw(frappe._("{0} must be unique").format(frappe._("Route")))

	def validate_linked_resources(self):
		for row in self.linked_resources:
			if row.booking_resource == self.name:
				frappe.throw(frappe._("A resource cannot include itself as a linked resource."))
			if int(row.qty) < 1:
				frappe.throw(frappe._("Linked resource quantity must be at least 1."))

	def bookings_validate_and_show_messages(self):
		if not self.prices:
			frappe.msgprint(
				frappe._("Make sure to have at least one price for this resource, or disable it.")
			)

		if frappe.cint(self.simultaneous_bookings_allowed) > 1:
			if not frappe.db.get_single_value("Booking Settings", "enable_simultaneous_booking"):
				frappe.throw(frappe._("Please enable simultaneous resource bookings in Booking Settings."))

	def on_update(self):
		super().on_update()

	def on_trash(self):
		super().on_trash()
		if item_doc := self.get_item_doc():
			item_doc.db_set("disabled", 1)

	def sync_item(self):
		item_doc = self.get_item_doc()

		uoms = self.bookings_get_uoms()
		default_uom = self.bookings_get_default_uom()
		sales_uom = default_uom or item_doc.sales_uom
		stock_uom = default_uom or item_doc.stock_uom

		item_doc.update(
			{
				"description": self.description or item_doc.description,
				"disabled": self.disabled,
				"image": self.image,
				"is_sales_item": 1,
				"item_name": self.label,
				"item_group": self.item_group or item_doc.item_group,
				"sales_uom": sales_uom,
				"simultaneous_bookings_allowed": self.simultaneous_bookings_allowed,
				"stock_uom": stock_uom,
			}
		)

		item_doc.uoms = []
		for uom in uoms:
			if uom not in [x.uom for x in item_doc.uoms]:
				item_doc.append("uoms", {"uom": uom, "conversion_factor": 1})

		if taxes := self.bookings_get_item_taxes():
			item_doc.taxes = taxes

		item_doc.save()

		self.item = item_doc.name
		self.description = item_doc.description

	def can_skip_cart(self, **kwargs) -> bool | None:
		"""Whether the current user may book this resource without going through the cart.

		Ported from the former webshop ``WebsiteItem.can_skip_cart`` + bookings override:
		allowed by role (Booking Settings) or for holders of an active contract on this resource.
		"""
		from erpnext.controllers.website_list_for_contact import get_customers_suppliers

		skip_cart_role = frappe.db.get_single_value("Booking Settings", "role_allowed_to_skip_cart")
		if skip_cart_role and skip_cart_role in frappe.get_roles():
			return True

		customers, _ = get_customers_suppliers("Booking Contract", frappe.session.user)
		if not customers:
			return

		if get_active_contracts_for(resource=self.name, customers=customers):
			return True

	@frappe.whitelist()
	def get_item_group(self):
		if self.item:
			return frappe.db.get_value("Item", self.item, "item_group")

		return get_default_item_group()

	def get_item_doc(self) -> "Item":
		if self.item:
			return frappe.get_doc("Item", self.item)  # type: ignore
		else:
			item_doc: "Item" = frappe.new_doc("Item")  # type: ignore
			item_doc.item_code = f"{self.label} ({frappe._('Bookings')})"
			# TODO: Automatically set a hierarchy based on resource groups?
			item_doc.item_group = self.item_group
			item_doc.is_stock_item = False
			return item_doc

	def bookings_get_uoms_multiselect(self):
		return [{"uom": uom_name} for uom_name in self.bookings_get_uoms() if uom_name]

	def bookings_get_uoms(self) -> list[str]:
		new_prices = self.prices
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
			# raise frappe.ValidationError(("Please set at least one UOM for this resource."))
			return str(frappe.db.get_single_value("Booking Settings", "minute_uom"))

	def bookings_get_item_taxes(self):
		return None  # TODO: Handle item-based taxes
		# return [{"tax_category": "", "item_tax_template": "..."}]

	def get_new_prices_from_form(self):
		return self.prices

	def get_prices_from_db(self):
		if doc := self.get_latest():  # type: ignore
			doc: "BookingResource"
			return doc.prices + self.bookings_load_prices()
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
		old_prices = self.get_prices_from_db() or []

		removed = set(self.pricing_unique_key(d) for d in old_prices) - set(
			self.pricing_unique_key(d) for d in new_prices
		)

		for doc in old_prices:
			if self.pricing_unique_key(doc) in removed:
				doc.item = self.item
				BookingResourcePricingHandler.delete_item_price(doc)

		for doc in new_prices:
			if self.pricing_unique_key(doc) not in removed:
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

	def get_website_prices(self):
		return list(get_website_prices(self))

	@frappe.whitelist()
	def grab_prices_from_price_list(self):
		self.prices = []
		for p in self.bookings_load_prices():
			p.name = None
			p.parent = None
			p.parenttype = None
			p.parentfield = None
			self.append("prices", p)
		return self

	@frappe.whitelist()
	def grab_contract_types(self):
		contract_type = frappe.qb.DocType("Booking Contract Type")
		contract_resources = frappe.qb.DocType("Booking Contract Resources")
		recurrence_period = frappe.qb.DocType("Recurrence Period")

		query = (
			frappe.qb.from_(contract_type)
			.inner_join(contract_resources)
			.on(
				(contract_resources.parent == contract_type.name)
				& (contract_resources.parenttype == "Booking Contract Type")
				& (contract_resources.booking_resource == self.name)
			)
			.inner_join(recurrence_period)
			.on(recurrence_period.name == contract_type.billing_recurrence)
			.where(contract_type.disabled == 0)
			.select(
				contract_type.contract_type.as_("label"),
				contract_type.name.as_("contract_type"),
				recurrence_period.billing_interval.as_("uom"),
				contract_type.recurring_billing_item,
				contract_type.billing_recurrence,
			)
		)
		res = query.run(as_dict=True)
		for r in res:
			r["website_item_route"] = None
		return res


def get_active_contracts_for(resource: str, customers: list[str]) -> list[str]:
	if not resource:
		return []
	if not customers or not isinstance(customers, list):
		return []

	contract = frappe.qb.DocType("Booking Contract")
	contract_resources = frappe.qb.DocType("Booking Contract Resources")
	query = (
		frappe.qb.from_(contract)
		.inner_join(contract_resources)
		.on(
			(contract_resources.parent == contract.name)
			& (contract_resources.parenttype == "Booking Contract")
			& (contract_resources.booking_resource == resource)
		)
		.select(contract.name)
		.where(contract.customer.isin(customers))
		.where(contract.docstatus == 1)
		.where(contract.status.isin(["Active"]))
	)

	contracts = query.run(as_dict=True)
	return [c.name for c in contracts]
