# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Multi-company ("multi-venue") rules for the bookings portal.

When multi-company is enabled in Booking Settings, the visitor chooses a Booking Venue. The company of
the venue becomes the current company (cookie `company`): it selects the cart settings, the company
that invoices, and what the catalogue shows.

Visibility rule for Items and Item Groups (field `only_companies`):
- no company listed: visible for every company;
- companies listed: visible only for these companies.

Once a venue is chosen, a Booking Resource with a venue is visible only for this venue; a resource
without venue is visible for every venue of its company.
"""

import datetime
from collections import defaultdict
from urllib.parse import unquote

import frappe
from frappe import _

VENUE_COOKIE_NAME = "bookings_venue"
VENUE_FLAG_NAME = "bookings_current_venue"
DROPPED_ITEMS_CACHE_KEY = "bookings_cart_dropped_items"


def get_settings():
	return frappe.get_cached_doc("Booking Settings")


def is_enabled() -> bool:
	return bool(get_settings().enable_multi_companies)


def get_catalogue_company() -> str | None:
	"""Company that filters the catalogue, or None when nothing must be filtered.

	Without a selected venue, the default cart company applies, as for the cart.
	"""
	settings = get_settings()
	if not settings.enable_multi_companies:
		return None
	return settings.multicompany_get_current_company() or settings.get("cart_company")


def get_visible_names(doctype: str, names, company: str | None) -> set:
	"""Return the subset of `names` (Item or Item Group) visible for `company`."""
	names = {name for name in names if name}
	if not company or not names:
		return names

	tags = defaultdict(set)
	for row in frappe.get_all(
		"Booking Selected Company",
		filters={"parenttype": doctype, "parentfield": "only_companies", "parent": ("in", list(names))},
		fields=["parent", "company"],
	):
		tags[row.parent].add(row.company)

	return {name for name in names if not tags.get(name) or company in tags[name]}


def is_visible(doctype: str, name: str | None, company: str | None = None) -> bool:
	if not name:
		return True
	company = company or get_catalogue_company()
	return name in get_visible_names(doctype, [name], company)


def filter_resources(resources: list, company: str | None = None, venue: str | None = None) -> list:
	"""Keep the resources (dicts with `item` and `venue`) visible for the company and the venue.

	Without arguments, use the current company and venue. A resource without venue is visible for
	every venue of its company.
	"""
	if company is None:
		company, venue = get_catalogue_company(), get_current_venue()
	if not company:
		return resources
	visible = get_visible_names("Item", [r.get("item") for r in resources], company)
	return [
		r
		for r in resources
		if r.get("item") in visible and (not venue or not r.get("venue") or r.get("venue") == venue)
	]


def is_resource_visible(resource) -> bool:
	return bool(filter_resources([{"item": resource.item, "venue": resource.get("venue")}]))


def validate_resource_for_company(resource):
	if not is_resource_visible(resource):
		frappe.throw(
			_("{0} cannot be booked at the selected venue. Please choose another venue.").format(
				frappe.bold(resource.label or resource.name)
			),
			title=_("Not available at this venue"),
		)


# Venues


def get_venues() -> list[dict]:
	"""Booking Venues the visitor can choose: their company is an allowed company."""
	settings = get_settings()
	if not settings.enable_multi_companies:
		return []

	labels = {row.company: row.get("_label") or row.company for row in settings.cart_settings_overrides}
	if not labels:
		return []

	venues = frappe.get_all(
		"Booking Venue",
		filters={"company": ("in", list(labels))},
		fields=["name", "label", "company", "description", "image", "published_address"],
		order_by="label asc",
	)
	addresses = _get_address_lines([v.published_address for v in venues])
	return [
		{
			"name": v.name,
			"label": v.label,
			"company": v.company,
			"company_label": labels.get(v.company),
			"description": v.description,
			"image": v.image,
			"address": addresses.get(v.published_address),
		}
		for v in venues
	]


def _get_address_lines(addresses: list) -> dict:
	addresses = [a for a in addresses if a]
	if not addresses:
		return {}
	rows = frappe.get_all(
		"Address",
		filters={"name": ("in", addresses)},
		fields=["name", "address_line1", "pincode", "city"],
	)
	return {
		row.name: ", ".join(
			filter(None, [row.address_line1, " ".join(filter(None, [row.pincode, row.city]))])
		)
		for row in rows
	}


def get_current_venue() -> str | None:
	"""Venue from the cookie, when it still matches the current company."""
	cached = frappe.flags.get(VENUE_FLAG_NAME, 0)
	if cached != 0:
		return cached

	venue = None
	if is_enabled():
		try:
			venue = frappe.request.cookies.get(VENUE_COOKIE_NAME)
		except (AttributeError, RuntimeError):
			venue = None
		venue = unquote(venue) if venue else None
		company = get_settings().multicompany_get_current_company()
		if not venue or not company or frappe.db.get_value("Booking Venue", venue, "company") != company:
			venue = None

	frappe.flags[VENUE_FLAG_NAME] = venue
	return venue


def select_venue(venue: str) -> dict:
	"""Make `venue` and its company the current ones (cookies), and return the venue."""
	from bookings.bookings.doctype.booking_settings.booking_settings import multicompany_write_cookie

	selected = next((v for v in get_venues() if v["name"] == venue), None)
	if not selected:
		frappe.throw(_("This venue is not available."), frappe.DoesNotExistError)

	multicompany_write_cookie(selected["company"])
	_write_venue_cookie(selected["name"])
	return selected


def _write_venue_cookie(venue: str | None):
	frappe.flags[VENUE_FLAG_NAME] = venue
	if not hasattr(frappe.local, "cookie_manager"):
		return
	if venue:
		expires = datetime.datetime.now() + datetime.timedelta(days=14)
		frappe.local.cookie_manager.set_cookie(VENUE_COOKIE_NAME, venue, expires=expires)
	else:
		frappe.local.cookie_manager.delete_cookie(VENUE_COOKIE_NAME)


def get_portal_context() -> dict:
	"""Multi-company state for the bookings portal (SPA)."""
	if not is_enabled():
		return {"enabled": False}

	venues = get_venues()
	current = get_current_venue()
	return {
		# The venue step is required only when the visitor has a venue to choose.
		"enabled": bool(venues),
		"venues": venues,
		"current_venue": next((v for v in venues if v["name"] == current), None),
	}


def read_request_venue():
	"""Apply `?venue=` and `?selected_company=` when the portal page loads, for every visitor.

	An invalid value clears the selection instead of redirecting the visitor.
	"""
	from bookings.bookings.doctype.booking_settings.booking_settings import (
		multicompany_clear_cookie,
		multicompany_read_and_update_cookie,
	)

	if not is_enabled():
		return

	if venue := frappe.form_dict.get("venue"):
		try:
			select_venue(venue)
			return
		except frappe.DoesNotExistError:
			_write_venue_cookie(None)

	try:
		multicompany_read_and_update_cookie()
	except frappe.Redirect:
		frappe.local.flags.redirect_location = None
		multicompany_clear_cookie()
		_write_venue_cookie(None)


# Cart lines dropped because their item does not belong to the cart company


def remember_dropped_items(item_names: list[str]):
	if frappe.session.user == "Guest" or not item_names:
		return
	key = f"{DROPPED_ITEMS_CACHE_KEY}|{frappe.session.user}"
	previous = frappe.cache.get_value(key) or []
	frappe.cache.set_value(key, list(dict.fromkeys(previous + item_names)), expires_in_sec=3600)


def pop_dropped_items() -> list[str]:
	if frappe.session.user == "Guest":
		return []
	key = f"{DROPPED_ITEMS_CACHE_KEY}|{frappe.session.user}"
	items = frappe.cache.get_value(key) or []
	if items:
		frappe.cache.delete_value(key)
	return items
