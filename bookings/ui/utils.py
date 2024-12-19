from datetime import datetime
from operator import itemgetter
from typing import TYPE_CHECKING

import frappe
from frappe.utils.caching import request_cache
from webshop.webshop.shopping_cart.cart import _get_cart_quotation, get_party

from bookings.ui.types import option_t

if TYPE_CHECKING:
	from erpnext.selling.doctype.customer.customer import Customer
	from frappe.desk.doctype.event.event import Event


def ui_get_party(customer: str | None = None) -> "Customer":
	selected_customer_name = customer or frappe.get_request_header("X-Webshop-Customer", "")

	if selected_customer_name:
		has_portal_access = frappe.db.exists(
			"Portal User",
			{
				"parent": selected_customer_name,
				"parenttype": "Customer",
				"user": frappe.session.user,
			},
		)
		if has_portal_access:
			return frappe.get_cached_doc("Customer", selected_customer_name)  # type: ignore

	return get_party()  # type: ignore


def ui_get_cart(customer: str | None = None):
	cart = _get_cart_quotation(party=ui_get_party(customer))
	return cart


def normalize_utc_to_system(s: datetime | str | None) -> datetime | None:
	if not s:
		return None
	if isinstance(s, datetime):
		s = s.isoformat()
	if s.endswith("Z"):
		d = get_datetime(s.rstrip("Z"))
		assert d
		d = convert_utc_to_system_timezone(d)
		d = d.replace(tzinfo=None)
		return d
	return get_datetime(s)


def convert_system_time_to_utc(dt: datetime):
	from pytz import timezone

	if not dt.tzinfo:
		tzinfo = timezone(get_system_timezone())
		dt = tzinfo.localize(dt)
	return dt.astimezone(timezone("UTC"))


def ui_translate_options(options: list[option_t], context: str | None = None) -> list[option_t]:
	return sorted(
		(
			{
				"label": frappe._(opt["label"], context=context),
				"value": opt["value"],
			}
			for opt in options
		),
		key=itemgetter("label"),
	)


def ui_get_event(id: str) -> "Event":
	doc: "Event" = frappe.get_cached_doc("Event", id)  # type: ignore
	if not doc.has_permission("read"):
		# If user is Admin
		doc.has_website_permission("read", frappe.session.user)
	return doc

@request_cache
def ui_get_settings():
	return frappe.get_cached_doc("Bookings Portal Settings")
