from collections import defaultdict
from typing import TYPE_CHECKING

import frappe
import frappe.permissions
from erpnext.venue.doctype.item_booking.item_booking import remove_booked_slot
from frappe.query_builder.functions import Coalesce, Count
from frappe.utils.data import get_weekdays
from webshop.webshop.doctype.webshop_settings.webshop_settings import get_shopping_cart_settings
from webshop.webshop.product_data_engine.query import ProductQuery

from bookings.ui.utils import ui_get_cart

if TYPE_CHECKING:
	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource


@frappe.whitelist(allow_guest=True)
def list_resource_groups():
	BR = frappe.qb.DocType("Booking Resource")
	IG = frappe.qb.DocType("Item Group")

	image = Coalesce(IG.image, BR.image).as_("image")

	query = (
		frappe.qb.from_(BR)
		.select(IG.name, IG.route, image, IG.website_title, IG.description, Count(1).as_("n_resources"))
		.join(IG)
		.on(IG.name == BR.item_group)
		.where((BR.published == 1) & (BR.item_group.isnotnull()) & (IG.show_in_website == 1))
		.groupby(IG.name)
	)
	groups = query.run(as_dict=True)

	return groups


@frappe.whitelist(allow_guest=True)
def get_resource_group(route: str):
	fields = ["name", "route", "image", "website_title", "description"]
	filters = {"route": route, "show_in_website": 1}
	perms = None

	if frappe.has_permission("Item Group", "write"):
		fields.append("show_in_website")
		filters.pop("show_in_website", None)
		perms = {"write": True}

	values = frappe.db.get_value("Item Group", filters, fields, as_dict=True)
	if not values:
		frappe.throw("404")
	values.resources = [
		x for x in _get_resources({"item_groups": [values.name]})["items"] if x.get("resource")
	]
	values.doctype = "Item Group"
	values._perms = perms
	return values


@frappe.whitelist(allow_guest=True)
def get_resources():
	return [x for x in _get_resources()["items"] if x.get("resource")]


@frappe.whitelist(allow_guest=True)
def get_resource(route: str):
	resource: "BookingResource" = frappe.get_cached_doc("Booking Resource", {"route": route})  # type: ignore
	can_write = resource.has_permission("write")

	if not can_write and not resource.published:
		raise frappe.DoesNotExistError

	perms = None
	if can_write:
		perms = {"write": True}

	website_item_data = frappe.db.get_value(
		"Website Item",
		resource.website_item,
		["name", "route", "website_image", "web_item_name", "description", "web_long_description"],
		as_dict=True,
	)

	venue = None
	if v := resource.get("venue"):
		venue = {
			"id": v,
			"name": v,
			"label": frappe.get_cached_value("Booking Venue", v, "label"),
		}

	return {
		"name": resource.name,
		"item_code": resource.item,
		"item_group": resource.item_group,
		"route": resource.route,
		"html_description": resource.html_description,
		"website_item": resource.website_item,
		"website_item_data": website_item_data,
		"can_write": can_write,
		"services": resource.render_services(),
		"prices": [x.__dict__ for x in resource.get_website_prices()],
		"contracts": resource.grab_contract_types(),
		"schedule": get_schedule(route),
		"venue": venue,
		"_perms": perms,
	}


@frappe.whitelist(allow_guest=True)
def get_customers():
	if frappe.session.user == "Guest":
		return []
	return frappe.get_all(
		"Portal User",
		{
			"parenttype": "Customer",
			"parentfield": "portal_users",
			"user": frappe.session.user,
		},
		pluck="parent",
	)


@frappe.whitelist(allow_guest=True)
def get_schedule(route: str):
	resource: "BookingResource" = frappe.get_cached_doc("Booking Resource", {"route": route, "published": 1})  # type: ignore

	cals: set[str | None] = set()
	cals.add(resource.default_calendar)
	cals.union(p.calendar for p in resource.prices)
	cals.difference_update({"", None})

	schedules: list[tuple[str, str, str]] = frappe.get_all(
		"Item Booking Calendars",
		filters={"parent": ("in", cals)},
		fields=["day", "start_time", "end_time"],
		as_list=True,
	)

	mapp = defaultdict(set)
	for day, start_time, end_time in schedules:
		mapp[day].add(str(start_time).zfill(8)[:5] + "-" + str(end_time).zfill(8)[:5])

	return [
		(
			frappe._(day),
			", ".join(sorted(mapp[day])),
		)
		for day in get_weekdays()
		if mapp[day]
	]
	# mapp = defaultdict(set)
	# for day, start_time, end_time in schedules:
	# 	mapp[day].add(str(start_time).zfill(8))
	# 	mapp[day].add(str(end_time).zfill(8))
	# out: list[tuple[str, str, str]] = []
	# for day in get_weekdays():
	# 	if m := mapp[day]:
	# 		out.append((day, min(m), max(m)))
	# return out


@frappe.whitelist(allow_guest=True)
def get_cart(customer: str | None = None):
	return ui_get_cart(customer)


@frappe.whitelist(allow_guest=True)
def get_cart_settings(customer: str | None = None):
	from webshop.webshop.shopping_cart.cart import get_shopping_cart_settings

	return get_shopping_cart_settings()


@frappe.whitelist(allow_guest=True)
def get_website_theme():
	from frappe.website.doctype.website_theme.website_theme import WebsiteTheme, get_active_theme

	th: "WebsiteTheme" = get_active_theme()  # type: ignore
	if not th:
		return {}

	def _color(name: str | None):
		if name:
			return frappe.db.get_value("Color", name, "color")

	return {
		"background_color": _color(th.background_color),
		"light_color": _color(th.light_color),
		"primary_color": _color(th.primary_color),
		"sidebar_color": _color(th.sidebar_color),
		"text_color": _color(th.text_color),
		"button_gradients": th.button_gradients,
		"button_rounded_corners": th.button_rounded_corners,
		"button_shadows": th.button_shadows,
		"dark_color": th.dark_color,
		"font_properties": th.font_properties,
		"font_size": th.font_size,
		"google_font": th.google_font,
	}


@frappe.whitelist(allow_guest=True)
def get_website_settings():
	return frappe.get_single("Website Settings").as_dict()


def _get_resources(filters=None):
	# from webshop.templates.pages.book_resources import get_items
	filters = frappe.parse_json(filters) if filters else {}

	query_filters = [
		["enable_item_booking", "=", 1],
		["published", "=", 1],
	]
	if filters.get("item_groups"):
		query_filters.append(["item_group", "in", filters.get("item_groups")])

	search_term = filters.get("search", "")

	# Perform query to get items
	engine = ProductQuery()
	engine.page_length = 999999999
	engine.filters = query_filters
	data = engine.query(fields={}, search_term=search_term, start=0, item_group=None)
	data["settings"] = get_shopping_cart_settings()

	suffix = data["settings"].get("price_display_suffix_custom") or ""

	for item in data["items"]:
		try:
			doc = frappe.get_cached_doc("Booking Resource", {"website_item": item["name"], "published": 1})
			item["resource"] = doc.as_dict(no_private_properties=True, no_default_fields=True)
			if p := (doc.prices and doc.prices[0]):
				item["formatted_resource_price"] = frappe._("À partir de {0} {1} / {2}").format(
					p.get_formatted("rate"),
					suffix,
					p.get_formatted("uom"),
				)
			if n_seats := doc.simultaneous_bookings_allowed:
				item["formatted_number_of_seats"] = frappe._("{0} places").format(n_seats)
		except frappe.DoesNotExistError:
			frappe.clear_last_message()

	return data

	# BR = frappe.qb.DocType("Booking Resource")
	# BRP = frappe.qb.DocType("Booking Resource Pricing")
	# query = (
	# 	frappe.qb.from_(BR)
	# 	.join(BRP)
	# 	.on(
	# 		(BRP.parent == BR.name)
	# 		& (BRP.parenttype == "Booking Resource")
	# 		& (BRP.parentfield == "prices")
	# 	)
	# 	.select(BR.name, BRP.name.as_("p"))
	# 	.where(
	# 		# BR.website_item.isin([it["name"] for it in data["items"]])
	# 		BRP.idx == 1
	# 	)
	# )

	# badges
	# services
