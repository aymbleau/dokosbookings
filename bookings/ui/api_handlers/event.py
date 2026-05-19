import json
import re
from datetime import datetime
from typing import TYPE_CHECKING

import frappe
import geopy
import geopy.geocoders
import geopy.location
from erpnext.accounts.party import get_default_price_list
from erpnext.stock.get_item_details import get_item_details, get_price_list_currency_and_exchange_rate
from frappe.contacts.doctype.address.address import get_address_display, get_condensed_address
from frappe.desk.doctype.event.event import Event
from frappe.desk.doctype.event.event import get_events as frappe_get_events
from frappe.utils import nowdate, strip_html_tags
from frappe.utils.caching import redis_cache
from frappe.utils.data import get_datetime
from webshop.webshop.doctype.webshop_settings.webshop_settings import get_shopping_cart_settings

from bookings.bookings.doctype.event_registration.event.event import get_capacity_info
from bookings.ui.types import event_t
from bookings.ui.utils import (
	normalize_utc_to_system,
	pick,
	ui_get_company,
	ui_get_event,
	ui_get_item_details,
	ui_get_party,
)

if TYPE_CHECKING:
	from frappe.contacts.doctype.address.address import Address
	from frappe.desk.doctype.event.event import Event


KEYS = {
	"all_day",
	"allow_cancellations",
	"allow_registrations",
	"category",
	"color",
	"description",
	"ends_on",
	"image",
	"name",
	"registration_form",
	"registration_item_code",
	"repeat_this_event",
	"repeat_till",
	"rrule",
	"starts_on",
	"status",
	"subject",
	"venue",
}


@frappe.whitelist(allow_guest=True)
def list_events(
	q: str = "", after_dt: str | None = None, before_dt: str | None = None, limit=0
) -> list[event_t]:
	start = normalize_utc_to_system(after_dt) or datetime.now()
	end = normalize_utc_to_system(before_dt) or datetime.max

	out: list[event_t] = []

	events: "list[Event]" = frappe_get_events(
		start=start.date(),
		end=end.date(),
		filters={
			"subject": ("like", f"%{q}%"),
			# "status": ("not in", ("Not Confirmed", "Closed", "Completed", "Cancelled"))
		},
		field_map={
			"registration_item_code": "registration_item_code",
			"visible_for": "visible_for",
			"role": "role",
			"_liked_by": "_liked_by",
			"category": "category",
			"venue": "venue",
		},
		limit_page_length=limit,
		ignore_permissions=True,  # Ignore field-level read permission
	)  # type: ignore

	item_codes = {str(e.registration_item_code) for e in events if e.registration_item_code}
	item_infos = {item_code: ui_get_item_details(item_code) for item_code in item_codes}

	my_roles = frappe.get_roles()

	registered_events = set(get_registered_events())

	for event in events:
		if event.visible_for != "All" and event.role not in my_roles:
			continue

		out.append(
			{
				"id": str(event.name),
				"subject": str(event.subject or ""),
				"description": str(event.description or ""),
				"starts_on": get_datetime(event.starts_on).isoformat() if event.starts_on else "",
				"ends_on": get_datetime(event.ends_on).isoformat() if event.ends_on else "",
				"image": str(event.image or ""),
				"category_label": str(event.category or ""),
				"venue_label": str(event.venue or ""),
				"registration_item": item_infos.get(event.registration_item_code),
				"liked_by_me": frappe.session.user in get_liked_by(event),
				"registered_by_me": event.name in registered_events,
				"status": event.status,
			}
		)

	return out


def get_liked_by(event):
	liked_by = getattr(event, "_liked_by", None)
	if liked_by:
		return json.loads(liked_by)
	else:
		return []


def get_registered_events() -> list[str]:
	event = frappe.qb.DocType("Event")
	event_registration = frappe.qb.DocType("Event Registration")

	query = (
		frappe.qb.from_(event_registration)
		.left_join(event)
		.on(event_registration.event == event.name)
		.select(event_registration.event)
		.where((event.starts_on >= nowdate()) | (event.repeat_till >= nowdate()))
		.where(
			(event_registration.user == frappe.session.user)
			| (event_registration.email == frappe.session.user)
		)
	)
	return query.run(pluck=True)


@redis_cache(ttl=60 * 60 * 24)
def _geocode(txt: str) -> geopy.location.Location:
	geolocator = geopy.geocoders.Nominatim(user_agent="dev-b8738a5659")
	return geolocator.geocode(txt)  # type: ignore


@frappe.whitelist(allow_guest=True)
def get_event(id: str) -> event_t:
	doc = ui_get_event(id)
	out = pick(doc, KEYS)
	out["id"] = out["name"] = doc.name
	out["doctype"] = "Event"

	if doc.published_address:
		addr: "Address" = frappe.get_cached_doc("Address", doc.published_address)  # type: ignore
		addr_html: str = get_address_display(addr.as_dict())  # type: ignore
		out["published_address_html"] = addr_html

		clean_addr_text = strip_html_tags(re.sub(r"<br[\s/]*>", "\n", addr_html).replace("\n", " "))
		try:
			if location := _geocode(clean_addr_text):
				out["published_address_geolocation"] = {
					"lat": location.latitude,
					"lon": location.longitude,
				}
		except Exception:
			frappe.log_error()

	# if doc.has_permission("write"):
	# 	out["_perms"] = {"write": True}

	if v := doc.get("venue"):
		out["venue"] = {
			"id": v,
			"name": v,
			"label": frappe.get_cached_value("Booking Venue", v, "label"),
		}

	if v := doc.get("category"):
		out["category"] = {
			"id": v,
			"name": v,
			"label": frappe.get_cached_value("Booking Event Category", v, "label"),
		}

	if grants_badge_type := doc.get("grants_badge_type"):
		out["grants_badge"] = {"name": grants_badge_type}

	if (party := ui_get_party()) and (item_code := doc.get("registration_item_code")):
		price_list: str = get_default_price_list(party) or get_shopping_cart_settings().price_list
		args = frappe._dict(
			{
				"company": ui_get_company(),
				"customer": party.name,
				"item_code": item_code,
				"price_list": price_list,
				"selling_price_list": price_list,
				"doctype": "Quotation",
			}
		)
		pl_details = get_price_list_currency_and_exchange_rate(args)  # order matters
		args.currency = pl_details.price_list_currency  # type: ignore
		it_details = get_item_details(args)
		it_details.update(pl_details)
		out["registration_item"] = {
			"item_code": item_code,
			"rate": it_details.price_list_rate,
			"currency": it_details.price_list_currency,
		}

	out["capacity_info"] = get_capacity_info(doc)  # type: ignore

	out["registrations"] = frappe.get_all(
		"Event Registration",
		fields=["name", "docstatus", "amount", "first_name", "last_name", "payment_status"],
		filters=dict(user=frappe.session.user, event=doc.name),
	)

	out["liked_by_me"] = frappe.session.user in doc.get_liked_by()

	return out


@frappe.whitelist(allow_guest=True)
def download_ical(id: str):
	from icalendar import Calendar, vCalAddress, vText
	from icalendar import Event as vCalEvent

	from bookings.ui.utils import convert_system_time_to_utc

	host_name = frappe.local.site

	doc: "Event" = frappe.get_cached_doc("Event", id)  # type: ignore
	doc.has_website_permission("read", frappe.session.user)

	cal = Calendar()
	cal.add("prodid", "-//www.dokos.io//Dokos//")
	cal.add("version", "2.0")
	cal.add("calscale", "GREGORIAN")

	event = vCalEvent()
	event.add("summary", doc.subject)
	event.add("dtstart", convert_system_time_to_utc(doc.starts_on))
	event.add("dtend", convert_system_time_to_utc(doc.ends_on or doc.starts_on))

	event["uid"] = f"{convert_system_time_to_utc(doc.starts_on).isoformat()}/{doc.name}@{host_name}"
	# event["rrule"] = str(doc.rrule)

	if doc.description:
		event.add("description", doc.description)

	if doc.published_address:
		event["location"] = vText(
			get_condensed_address(frappe.get_cached_doc("Address", doc.published_address))
		)

	cal.add_component(event)

	frappe.response["filename"] = f"{doc.name}.ics"
	frappe.response["filecontent"] = cal.to_ical()
	frappe.response["type"] = "binary"
