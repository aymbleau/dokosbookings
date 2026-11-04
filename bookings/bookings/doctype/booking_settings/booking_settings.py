# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import datetime
from dataclasses import dataclass
from typing import Literal
from urllib.parse import unquote

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, format_date, format_datetime, getdate

from bookings.controllers.raven import configure as configure_raven
from bookings.controllers.raven import get_raven_status, get_raven_status_message
from bookings.controllers.raven import validate_settings as validate_raven_settings


@dataclass
class venue_uom_info_t(frappe._dict):
	selector: Literal["long", "short"]
	target_type: Literal["Minute", "Day", "Week", "Month", "Year"]
	value: int | float
	from_uom: str
	to_uom: str


class BookingSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_cart_settings.booking_cart_settings import BookingCartSettings
		from bookings.bookings.doctype.booking_portal_links.booking_portal_links import BookingPortalLinks
		from bookings.bookings.doctype.booking_units_of_measure.booking_units_of_measure import (
			BookingUnitsofMeasure,
		)
		from bookings.bookings.doctype.booking_uom_conversion.booking_uom_conversion import (
			BookingUOMConversion,
		)

		allow_event_cancellation: DF.Check
		allow_subscription_cancellation: DF.Check
		cancellation_delay: DF.Duration | None
		cart_settings_overrides: DF.Table[BookingCartSettings]
		check_credits_valid_at_booking_date: DF.Check
		clear_item_booking_draft_duration: DF.Int
		contract_notification_template: DF.Link | None
		contracts_enabled: DF.Check
		day_uom: DF.Link | None
		desk_booking_confirmation_mode: DF.Literal["Never", "On Order", "On Payment"]
		display_subscriptions_in_calendar: DF.Check
		enable_multi_companies: DF.Check
		enable_simultaneous_booking: DF.Check
		invoices_enabled: DF.Check
		links: DF.Table[BookingPortalLinks]
		minute_uom: DF.Link | None
		month_uom: DF.Link | None
		no_overlap_per_item: DF.Check
		not_confirmed_bookings_block_slot: DF.Check
		orders_enabled: DF.Check
		perm_management_enabled: DF.Check
		planning_login_required: DF.Check
		portal_booking_confirmation_mode: DF.Literal["Never", "On Order", "On Payment"]
		pubprofiles_allow_guest: DF.Check
		pubprofiles_enabled: DF.Check
		pubprofiles_role: DF.Link | None
		pubprofiles_show_bio: DF.Check
		pubprofiles_show_birth_date: DF.Check
		pubprofiles_show_email: DF.Check
		pubprofiles_show_interest: DF.Check
		pubprofiles_show_phone: DF.Check
		pubprofiles_show_website: DF.Check
		raven_enabled: DF.Check
		raven_member_role: DF.Link | None
		raven_workspace: DF.Data | None
		redirect_old_pages_to_new_portal: DF.Check
		refund_credit: DF.Check
		registration_item_code: DF.Link | None
		role_allowed_to_skip_cart: DF.Link | None
		sync_with_google_calendar: DF.Check
		tickets_enabled: DF.Check
		venue_long_uoms: DF.Table[BookingUOMConversion]
		venue_units_of_measure: DF.Table[BookingUnitsofMeasure]
		week_uom: DF.Link | None
		weekly_digest_day_hour: DF.Time | None
		weekly_digest_email_group: DF.Link | None
		weekly_digest_enabled: DF.Check
		weekly_digest_recipient_type: DF.Literal["Role", "Email Group"]
		weekly_digest_role: DF.Link | None
		weekly_digest_week_day: DF.Literal[
			"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
		]
		weekly_digest_weeks_ahead: DF.Int
	# end: auto-generated types

	## Type hints for fields
	enable_multi_companies: bool
	cart_settings_overrides: dict

	def onload(self):
		# see: webshop_settings.py
		self.get("__onload").quotation_series = frappe.get_meta("Quotation").get_options("naming_series")

		raven_status, raven_version = get_raven_status()
		self.get("__onload").raven_status = raven_status
		if raven_status != "ok":
			self.get("__onload").raven_status_message = get_raven_status_message(raven_status, raven_version)

	def validate(self):
		# check that all selected companies are unique in the cart_settings_overrides,
		# even if disabled to avoid mistakes
		unique_companies = set()
		for override in self.cart_settings_overrides:
			if override.company in unique_companies:
				frappe.throw(
					frappe._("Company {0} is used more than once in the cart settings overrides").format(
						override.company
					)
				)
			unique_companies.add(override.company)

		if self.enable_multi_companies and not unique_companies:
			frappe.throw(frappe._("You must select at least one company in the cart settings overrides"))

		validate_raven_settings(self)

	def configure_uom_conversions(self):
		if self.minute_uom:
			for row in self.venue_units_of_measure:
				self.venue_upsert_uom_conversion(
					row.unit_of_measure, self.minute_uom, cint(row.duration) / 60
				)

		self.venue_configure_long_uom_conversions()

	def venue_upsert_uom_conversion(self, from_uom: str, to_uom: str, value: int | float):
		if not from_uom or not to_uom or value <= 0:
			return

		conversion = frappe.db.get_value(
			"UOM Conversion Factor",
			filters={"from_uom": from_uom, "to_uom": to_uom},
			fieldname=["name", "value"],
			as_dict=True,
			for_update=True,
		)
		if conversion and conversion.value == value:
			return

		if conversion:
			conversion = frappe.get_doc("UOM Conversion Factor", conversion)
		else:
			conversion = frappe.new_doc("UOM Conversion Factor")

		conversion.category = self.venue_make_time_category()
		conversion.from_uom = from_uom
		conversion.to_uom = to_uom
		conversion.value = value
		conversion.save(ignore_permissions=True)

	def get_uom_aliases(self):
		return {
			"Minute": self.minute_uom,
			"Day": self.day_uom,
			"Week": self.week_uom,
			"Month": self.month_uom,
			"Year": None,
		}

	def venue_configure_long_uom_conversions(self):
		uom_aliases = self.get_uom_aliases()
		for row in self.venue_long_uoms:
			to_uom = uom_aliases[row.target_type]
			if to_uom:
				self.venue_upsert_uom_conversion(row.from_uom, to_uom, row.value)

	def venue_make_time_category(self):
		category = frappe.db.exists("UOM Category", "Time")
		if not category:
			category = frappe.db.exists("UOM Category", _("Time"))

		if not category:
			category_doc = frappe.new_doc("UOM Category")
			category_doc.category_name = _("Time")
			category_doc.insert(ignore_permissions=True)
			category = category_doc.name

		return category

	def get_uom_infos(self) -> dict[str, venue_uom_info_t]:
		uom_aliases = self.get_uom_aliases()
		uom_infos = {}
		for long_uom in self.venue_long_uoms:
			base_uom = uom_aliases[long_uom.target_type]
			if not base_uom:
				continue
			uom_infos[long_uom.from_uom] = venue_uom_info_t(
				selector="long",
				target_type=long_uom.target_type,
				value=long_uom.value,
				from_uom=long_uom.from_uom,
				to_uom=base_uom,
			)
		for target_type in ("Month", "Week", "Day", "Year"):
			if uom := getattr(self, f"{target_type.lower()}_uom", None):
				uom_infos[uom] = venue_uom_info_t(
					selector="long",
					target_type=target_type,
					value=1,
					from_uom=uom,
					to_uom=uom,
				)
		if minute_uom := self.minute_uom:
			uom_infos[minute_uom] = venue_uom_info_t(
				selector="short",
				target_type="Minute",
				value=1,
				from_uom=minute_uom,
				to_uom=minute_uom,
			)
		return uom_infos

	def clear_cache(self):
		frappe.cache.delete_value("booking_settings_enable_multi_companies")
		return super().clear_cache()

	def on_update(self):
		old_doc = self.get_doc_before_save()
		did_change = False
		if old_doc:
			did_change = old_doc.enable_multi_companies != self.enable_multi_companies
		else:
			did_change = True
		if did_change:
			if self.enable_multi_companies:
				multicompany_create_custom_fields(self)
			else:
				multicompany_delete_custom_fields(self)

		self.configure_uom_conversions()

		if any(self.has_value_changed(f) for f in ("raven_enabled", "raven_member_role", "raven_workspace")):
			configure_raven(self)

	## Helpers
	def multicompany_is_company_allowed(self, company):
		if not self.enable_multi_companies:
			return True  # all companies are allowed if the feature is disabled

		for override in self.cart_settings_overrides:
			if override.company == company:
				# return override.enabled
				return True

		return False

	def multicompany_get_allowed_companies(self) -> list:
		return [override.company for override in self.cart_settings_overrides]

	def multicompany_get_dropdown(self, selected_company: str | None = None) -> list:
		selected_company = selected_company or self.multicompany_get_current_company()
		return [
			{
				"label": override.get("_label") or override.company,
				"value": override.company,
				"selected": override.company == selected_company,
			}
			for override in self.cart_settings_overrides
		]

	def multicompany_get_current_company(self):
		if self.enable_multi_companies:
			if company := multicompany_read_cookie(self):
				if self.multicompany_is_company_allowed(company):
					return company

	def multicompany_get_item_filter(self):
		NOT_ALLOWED = ["Booking Selected Company", "company", "=", ""]
		if self.enable_multi_companies:
			if company := self.multicompany_get_current_company():
				return ["Booking Selected Company", "company", "=", company]
			return NOT_ALLOWED
		return None

	def multicompany_get_item_filter_for_company(self, for_company=None):
		NOT_ALLOWED = ["Booking Selected Company", "company", "=", ""]
		if self.enable_multi_companies:
			if self.multicompany_is_company_allowed(for_company):
				return ["Booking Selected Company", "company", "=", for_company]
			return NOT_ALLOWED
		return None


MULTICOMPANY_COOKIE_NAME = "company"
MULTICOMPANY_FLAG_NAME = "multicompany_current_company"
MULTICOMPANY_CONTEXT_DROPDOWN = "multicompany_dropdown"
MULTICOMPANY_CONTEXT_CURRENT_COMPANY = "multicompany_current"


def multicompany_read_cookie(booking_settings=None):
	return multicompany_read_and_update_cookie(booking_settings)


def multicompany_read_and_update_cookie(booking_settings: "BookingSettings | None" = None):
	cached = frappe.flags.get(MULTICOMPANY_FLAG_NAME, 0)
	if cached != 0:
		return cached

	booking_settings: "BookingSettings" = booking_settings or frappe.get_single("Booking Settings")

	if not booking_settings.enable_multi_companies:
		multicompany_clear_cookie()  # clear the cookie + set cache
		return None

	# Read the selected company from the query string parameters
	# to overwrite the cookie "company" (MULTICOMPANY_COOKIE_NAME)
	# if valid.
	from_query = frappe.form_dict.get("selected_company", None)
	if from_query:
		is_valid = booking_settings.multicompany_is_company_allowed(from_query)
		if is_valid:
			multicompany_write_cookie(from_query)  # overwrite the cookie
			return from_query
		else:
			frappe.local.flags.redirect_location = "/"
			raise frappe.Redirect
	elif from_query == "":
		# front-end wants to clear of the cookie
		multicompany_clear_cookie()  # clear the cookie + set cache
		return None

	try:
		from_cookie = frappe.request.cookies.get(MULTICOMPANY_COOKIE_NAME, None)
		from_cookie = unquote(from_cookie) if from_cookie else None
		if booking_settings.multicompany_is_company_allowed(from_cookie):
			multicompany_write_cookie(from_cookie)  # refresh the cookie
			return from_cookie
	except RuntimeError:
		# frappe.request is not available in some contexts
		multicompany_clear_cookie()  # clear the cookie
		return None

	multicompany_clear_cookie()  # fallback: clear the cookie
	return None


def multicompany_write_cookie(value):
	frappe.flags[MULTICOMPANY_FLAG_NAME] = value
	if hasattr(frappe.local, "cookie_manager"):
		expires = datetime.datetime.now() + datetime.timedelta(days=14)
		frappe.local.cookie_manager.set_cookie(MULTICOMPANY_COOKIE_NAME, value, expires=expires)


def multicompany_clear_cookie():
	frappe.flags[MULTICOMPANY_FLAG_NAME] = None
	if hasattr(frappe.local, "cookie_manager"):
		frappe.local.cookie_manager.delete_cookie(MULTICOMPANY_COOKIE_NAME)


## Custom fields for multi company
def get_custom_fields_for_multicompany():
	def _get_fields(insert_after: str, depends_on: str | None = None):
		# hint for translation
		# frappe._('Show only for selected companies')
		# frappe._('Multi-venue mode')

		return [
			{
				"insert_after": insert_after,
				"fieldname": "_section_break_multicompany",
				"fieldtype": "Section Break",
				"label": "Multi-venue mode",
				"collapsible": 0,
				"depends_on": depends_on,
			},
			{
				"insert_after": "_section_break_multicompany",
				"fieldname": "only_companies",
				"fieldtype": "Table MultiSelect",
				"label": "Show only for the following companies",
				"options": "Booking Selected Company",
			},
		]

	return {
		"Item Group": _get_fields(insert_after="website_specifications", depends_on="show_in_website"),
		"Item": _get_fields(insert_after="brand", depends_on="is_sales_item"),
	}


def multicompany_create_custom_fields(booking_settings=None):
	if not booking_settings:
		booking_settings = frappe.get_single("Booking Settings")
		if not getattr(booking_settings, "enable_multi_companies", False):
			return

	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	custom_fields = get_custom_fields_for_multicompany()
	create_custom_fields(custom_fields)


def multicompany_delete_custom_fields(booking_settings):
	custom_fields = get_custom_fields_for_multicompany()
	for doctype, fields in custom_fields.items():
		for df in fields:
			docname = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": df["fieldname"]})

			if docname:
				frappe.delete_doc("Custom Field", docname)


@frappe.whitelist()
def create_role_profile_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	# For translations
	__ = _("All users associated with this customer will be attributed this role profile")
	__ = _("Role Profile")

	custom_fields = {}
	for dt, insert_after in {
		"Customer": "customer_primary_contact",
		"Subscription": "contact_person",
	}.items():
		df = dict(
			doctype=dt,
			fieldname="role_profile_name",
			label="Role Profile",
			fieldtype="Link",
			insert_after=insert_after,
			options="Role Profile",
			description="All users associated with this customer will be attributed this role profile",
		)
		custom_fields[dt] = [df]

	create_custom_fields(custom_fields)


@frappe.whitelist()
def get_duration_for_uom(uom, minute_uom):
	from bookings.bookings.doctype.resource_booking.resource_booking import get_uom_in_minutes

	return get_uom_in_minutes(uom, minute_uom) * 60


@frappe.whitelist()
def simultaneous_booking_enabled():
	return bool(frappe.db.get_single_value("Booking Settings", "enable_simultaneous_booking"))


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
		fields=["name", "subject", "starts_on", "ends_on", "all_day", "location", "description", "status"],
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
		{
			"events": events,
			"today": today,
			"next_week": end_date,
			"site_label": _get_weekly_digest_site_label(),
		},
	)


def _get_weekly_digest_site_label():
	"""Human-readable name of the current site, shown at the top of the digest.

	Falls back through the default Company name, the Website Settings app name and
	finally the raw site name so the email always carries a recognisable heading.
	"""
	label = frappe.defaults.get_global_default("company")
	if not label:
		label = frappe.db.get_single_value("Website Settings", "app_name")
	return label or frappe.local.site


def send_weekly_event_digest(force=False):
	"""Hourly scheduled task: sends an aggregate digest of upcoming public events to a role or email group if conditions match."""
	settings = frappe.get_single("Booking Settings")
	if not settings.weekly_digest_enabled:
		return

	if not force and (not settings.weekly_digest_week_day or not settings.weekly_digest_day_hour):
		return

	today = getdate()

	if not force and settings.weekly_digest_week_day and settings.weekly_digest_day_hour:
		from frappe.utils import now_datetime

		now = now_datetime()
		if now.strftime("%A") != settings.weekly_digest_week_day:
			return

		# The task runs hourly, so match on the hour only (the configured minute is
		# never guaranteed to coincide with the scheduler tick).
		if isinstance(settings.weekly_digest_day_hour, str):
			target_hour = int(settings.weekly_digest_day_hour.split(":")[0])
		else:
			target_hour = settings.weekly_digest_day_hour.seconds // 3600

		if now.hour != target_hour:
			return

		# Idempotency: never send more than once per day, even if the scheduler
		# fires several times within the target hour or backfills missed ticks.
		if settings.weekly_digest_last_sent and getdate(settings.weekly_digest_last_sent) == today:
			return

	end_date = add_days(today, 7 * cint(settings.weekly_digest_weeks_ahead or 1))

	events = frappe.get_all(
		"Event",
		filters={
			"event_type": "Public",
			"status": ["not in", ["Cancelled", "Closed"]],
			"starts_on": ["between", [today, end_date]],
		},
		fields=["name", "subject", "starts_on", "ends_on", "all_day", "location", "description", "status"],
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
			"site_label": _get_weekly_digest_site_label(),
		},
		header=[frappe._("Upcoming Events"), "blue"],
	)

	# Stamp the send so the idempotency guard blocks any further send today.
	frappe.db.set_single_value("Booking Settings", "weekly_digest_last_sent", today)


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
