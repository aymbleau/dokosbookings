import json
import re
from datetime import datetime
from functools import cached_property
from typing import TYPE_CHECKING

import frappe
import geopy
import geopy.geocoders
import geopy.location
from frappe.contacts.doctype.address.address import get_address_display, get_condensed_address
from frappe.desk.doctype.event.event import Event
from frappe.desk.doctype.event.event import get_events as frappe_get_events
from frappe.utils import nowdate, strip_html_tags
from frappe.utils.caching import redis_cache
from frappe.utils.data import get_datetime

from bookings.bookings.doctype.event_registration.event.event import get_capacity_info
from bookings.bookings.utils.pricing import RegistrationPrice, get_registration_item_code
from bookings.ui.types import event_t
from bookings.ui.utils import (
	normalize_utc_to_system,
	pick,
	ui_get_company,
	ui_get_event,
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
			"published": 1,
			# "status": ("not in", ("Not Confirmed", "Closed", "Completed", "Cancelled"))
		},
		field_map={
			"registration_item_code": "registration_item_code",
			"registration_amount": "registration_amount",
			"visible_for": "visible_for",
			"role": "role",
			"_liked_by": "_liked_by",
			"category": "category",
			"venue": "venue",
		},
		limit_page_length=limit,
		ignore_permissions=True,  # Ignore field-level read permission
	)  # type: ignore

	prices = RegistrationPriceLookup()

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
				"registration_item": prices.get(event.registration_item_code, event.registration_amount),
				"liked_by_me": frappe.session.user in get_liked_by(event),
				"registered_by_me": event.name in registered_events,
				"status": event.status,
			}
		)

	return out


class RegistrationPriceLookup:
	"""Registration prices for the session party, as the cart charges them.

	Guests get the default price of the shopping cart. Free events without a billing Item get None.
	"""

	def __init__(self):
		self._prices: dict[tuple, dict | None] = {}

	def get(self, item_code: str | None, registration_amount: float | None) -> dict | None:
		key = (item_code, registration_amount)
		if key not in self._prices:
			self._prices[key] = self._resolve(item_code, registration_amount)
		return self._prices[key]

	def _resolve(self, item_code: str | None, registration_amount: float | None) -> dict | None:
		item_code = get_registration_item_code(item_code)
		# Only priced Items depend on the customer: free events must not require a party.
		customer = self._customer if item_code else None
		price = RegistrationPrice.for_event(
			item_code, registration_amount, customer=customer, company=self._company
		)
		if not item_code and price.is_free:
			return None
		return price.as_dict()

	@cached_property
	def _customer(self) -> str | None:
		party = ui_get_party()
		return party.name if party else None

	@cached_property
	def _company(self) -> str | None:
		return ui_get_company()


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

	if price := RegistrationPriceLookup().get(
		doc.get("registration_item_code"), doc.get("registration_amount")
	):
		out["registration_item"] = price

	out["capacity_info"] = get_capacity_info(doc)  # type: ignore

	out["registrations"] = frappe.get_all(
		"Event Registration",
		fields=["name", "docstatus", "amount", "first_name", "last_name", "payment_status"],
		filters=dict(user=frappe.session.user, event=doc.name),
	)

	out["liked_by_me"] = frappe.session.user in doc.get_liked_by()
	out["attachments"] = _get_public_attachments(doc)

	return out


def _get_public_attachments(doc: "Event") -> list[dict]:
	"""Public files attached to the event, for download on the portal.

	Private files stay hidden. Files already shown on the page (the event image and
	images inside the description) are skipped.
	"""
	files = frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": "Event",
			"attached_to_name": doc.name,
			"is_private": 0,
			"is_folder": 0,
		},
		fields=["name", "file_name", "file_url"],
		order_by="creation asc",
	)
	shown_on_page = f"{doc.image or ''} {doc.description or ''}"
	return [f for f in files if f.file_url and f.file_url not in shown_on_page]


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
