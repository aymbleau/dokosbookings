from typing import TYPE_CHECKING

import frappe
import frappe.permissions
from frappe.query_builder.functions import Coalesce, Count

from bookings.ui.api_handlers.resource import _get_resources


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
