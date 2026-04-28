# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, format_date, format_datetime, getdate



class BookingSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from bookings.bookings.doctype.booking_portal_links.booking_portal_links import BookingPortalLinks
		from frappe.types import DF

		contract_notification_template: DF.Link | None
		contracts_enabled: DF.Check
		invoices_enabled: DF.Check
		links: DF.Table[BookingPortalLinks]
		orders_enabled: DF.Check
		perm_management_enabled: DF.Check
		pubprofiles_enabled: DF.Check
		pubprofiles_role: DF.Link | None
		pubprofiles_show_bio: DF.Check
		pubprofiles_show_birth_date: DF.Check
		pubprofiles_show_email: DF.Check
		pubprofiles_show_interest: DF.Check
		pubprofiles_show_phone: DF.Check
		pubprofiles_show_website: DF.Check
		redirect_old_pages_to_new_portal: DF.Check
		tickets_enabled: DF.Check
		venue_long_uoms: DF.Table[BookingUOMConversion]
		venue_units_of_measure: DF.Table[BookingUnitsofMeasure]
		week_uom: DF.Link | None
		weekly_digest_day_hour: DF.Time | None
		weekly_digest_email_group: DF.Link | None
		weekly_digest_enabled: DF.Check
		weekly_digest_recipient_type: DF.Literal["Role", "Email Group"]
		weekly_digest_role: DF.Link | None
		weekly_digest_week_day: DF.Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
		weekly_digest_weeks_ahead: DF.Int
	# end: auto-generated types


@frappe.whitelist()
def test_weekly_event_digest():
	"""Manually trigger the weekly digest — System Manager only."""
	if not frappe.has_permission("Booking Settings", ptype="write"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	send_weekly_event_digest(force=True)


@frappe.whitelist()
def get_weekly_event_digest_preview():
	"""Return the rendered HTML of the weekly digest email for in-form preview."""
	if not frappe.has_permission("Booking Settings", ptype="write"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	settings = frappe.get_single("Booking Settings")
	today = getdate()
	end_date = add_days(today, 7 * cint(settings.weekly_digest_weeks_ahead or 1))

	events = frappe.get_all(
		"Event",
		filters={
			"event_type": "Public",
			"status": ["not in", ["Cancelled", "Closed"]],
			"starts_on": ["between", [today, end_date]],
		},
		fields=["name", "subject", "starts_on", "ends_on", "all_day", "description", "status"],
		order_by="starts_on asc",
	)

	for event in events:
		if event.all_day:
			event.time_display = _("All Day")
			event.date_display = format_date(event.starts_on)
		else:
			event.time_display = format_datetime(event.starts_on, "hh:mm a")
			event.date_display = format_datetime(event.starts_on, "EEE, dd MMM yyyy")

	return frappe.render_template(
		"templates/emails/weekly_events.html",
		{"events": events, "today": today, "next_week": end_date},
	)


def send_weekly_event_digest(force=False):
	"""Minutely scheduled task: sends an aggregate digest of upcoming public events to a role or email group if conditions match."""
	settings = frappe.get_single("Booking Settings")
	if not settings.weekly_digest_enabled:
		return
	
	if not force and (not settings.weekly_digest_week_day or not settings.weekly_digest_day_hour):
		return


	if not force and settings.weekly_digest_week_day and settings.weekly_digest_day_hour:
		from frappe.utils import now_datetime
		now = now_datetime()
		if now.strftime("%A") != settings.weekly_digest_week_day:
			return
		
		if isinstance(settings.weekly_digest_day_hour, str):
			parts = settings.weekly_digest_day_hour.split(":")
			target_hour = int(parts[0])
			target_minute = int(parts[1]) if len(parts) > 1 else 0
		else:
			target_hour = settings.weekly_digest_day_hour.seconds // 3600
			target_minute = (settings.weekly_digest_day_hour.seconds // 60) % 60
			
		if now.hour != target_hour or now.minute != target_minute:
			return

	today = getdate()
	end_date = add_days(today, 7 * cint(settings.weekly_digest_weeks_ahead or 1))

	events = frappe.get_all(
		"Event",
		filters={
			"event_type": "Public",
			"status": ["not in", ["Cancelled", "Closed"]],
			"starts_on": ["between", [today, end_date]],
		},
		fields=["name", "subject", "starts_on", "ends_on", "all_day", "description", "status"],
		order_by="starts_on asc",
	)

	if not events:
		return

	for event in events:
		if event.all_day:
			event.time_display = _("All Day")
			event.date_display = format_date(event.starts_on)
		else:
			event.time_display = format_datetime(event.starts_on, "hh:mm a")
			event.date_display = format_datetime(event.starts_on, "EEE, dd MMM yyyy")

	recipients = _get_weekly_digest_recipients(settings)
	if not recipients:
		frappe.log_error(
			title=_("Weekly Event Digest: no recipients"),
			message=_(
				"The weekly event digest is enabled but no recipients could be resolved. "
				"Please check the Weekly Digest tab in Booking Settings."
			),
		)
		return

	frappe.sendmail(
		recipients=recipients,
		subject=frappe._("Weekly Events Digest"),
		template="weekly_events",
		args={
			"events": events,
			"today": today,
			"next_week": end_date,
		},
		header=[frappe._("Upcoming Events"), "blue"],
	)


def _get_weekly_digest_recipients(settings):
	if settings.weekly_digest_recipient_type == "Role" and settings.weekly_digest_role:
		user_names = frappe.get_all(
			"Has Role",
			filters={"role": settings.weekly_digest_role, "parenttype": "User"},
			pluck="parent",
		)
		if not user_names:
			return []
		return frappe.get_all(
			"User",
			filters={"name": ("in", user_names), "enabled": 1},
			pluck="email",
		)

	if settings.weekly_digest_recipient_type == "Email Group" and settings.weekly_digest_email_group:
		return frappe.get_all(
			"Email Group Member",
			filters={"email_group": settings.weekly_digest_email_group},
			pluck="email",
		)

	return []


@frappe.whitelist()
def get_booking_uoms(*args):
	valid_uoms: list[str] = []

	booking_settings = frappe.get_single("Booking Settings")
	for fieldname in ["minute_uom", "day_uom", "week_uom", "month_uom"]:
		if uom := booking_settings.get(fieldname):
			valid_uoms.append(uom)

	all_uoms = valid_uoms + frappe.get_all(
		"UOM Conversion Factor", filters={"to_uom": ("in", valid_uoms)}, pluck="from_uom"
	)

	out = []
	seen = set()
	for uom in all_uoms:
		if uom not in seen:
			out.append([uom])
			seen.add(uom)

	out.sort()
	return out
