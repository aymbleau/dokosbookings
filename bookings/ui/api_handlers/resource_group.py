from collections import defaultdict
from typing import TYPE_CHECKING

import frappe
import frappe.permissions
from frappe.query_builder.functions import Coalesce, Count

from bookings.bookings.utils import multicompany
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

	if company := multicompany.get_catalogue_company():
		groups = _filter_groups_for_company(groups, company, multicompany.get_current_venue())

	return groups


def _filter_groups_for_company(groups: list, company: str, venue: str | None = None) -> list:
	"""Keep the Item Groups visible for the company, and count only their resources visible for
	the company and the venue."""
	visible_groups = multicompany.get_visible_names("Item Group", [g.name for g in groups], company)
	resources = frappe.get_all(
		"Booking Resource",
		filters={"published": 1, "item_group": ("in", list(visible_groups) or [""])},
		fields=["item", "item_group", "venue"],
	)
	counts = defaultdict(int)
	for resource in multicompany.filter_resources(resources, company, venue):
		counts[resource.item_group] += 1

	out = []
	for group in groups:
		if counts.get(group.name):
			group.n_resources = counts[group.name]
			out.append(group)
	return out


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
	if not values or not (perms or multicompany.is_visible("Item Group", values.name)):
		frappe.throw("404")
	values.resources = [
		x for x in _get_resources({"item_groups": [values.name]})["items"] if x.get("resource")
	]
	values.doctype = "Item Group"
	values._perms = perms
	return values
