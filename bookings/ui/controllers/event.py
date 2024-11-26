from datetime import datetime

import frappe
from frappe.contacts.doctype.address.address import get_address_display, get_condensed_address
from frappe.desk.doctype.event.event import Event
from frappe.desk.doctype.event.event import get_events as frappe_get_events
from frappe.utils.data import get_datetime

from bookings.ui.types import event_t
from bookings.ui.utils import normalize_utc_to_system


@frappe.whitelist(allow_guest=True)
def list_events(
	q: str = "", after_dt: str | None = None, before_dt: str | None = None
) -> list[event_t]:
	start = normalize_utc_to_system(after_dt) or datetime.now()
	end = normalize_utc_to_system(before_dt) or datetime.max

	out: list[event_t] = []

	# name subject image status description color starts_on ends_on owner all_day event_type repeat_this_event rrule repeat_till
	for event in frappe_get_events(
		start=start.date(),
		end=end.date(),
		filters={
			"subject": ("like", f"%{q}%"),
		},
	):
		out.append(
			{
				"id": str(event.name),
				"subject": str(event.subject or ""),
				"description": str(event.description or ""),
				"starts_on": get_datetime(event.starts_on).isoformat() if event.starts_on else "",
				"ends_on": get_datetime(event.ends_on).isoformat() if event.ends_on else "",
				"image": str(event.image or ""),
			}
		)

	return out


@frappe.whitelist(allow_guest=True)
def get_event(id: str) -> event_t:
	doc: "Event" = frappe.get_cached_doc("Event", id)  # type: ignore
	doc.has_website_permission("read", frappe.session.user)

	out = doc.as_dict(no_private_properties=True, no_default_fields=True)
	out["id"] = out["name"] = doc.name

	if doc.published_address:
		addr = frappe.get_cached_doc("Address", doc.published_address)
		addr_html = get_address_display(addr.as_dict())
		out["published_address_html"] = addr_html

	return out


@frappe.whitelist(allow_guest=True)
def download_ical(id: str):
	from icalendar import Calendar
	from icalendar import Event as vCalEvent
	from icalendar import vCalAddress, vText

	from bookings.ui.utils import convert_system_time_to_utc

	host_name = frappe.local.site

	doc: "Event" = frappe.get_cached_doc("Event", id)  # type: ignore
	doc.has_website_permission("read", frappe.session.user)

	cal = Calendar()
	cal.add("prodid", "-//Dokos//dokos.io//")
	cal.add("version", "2.0")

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
