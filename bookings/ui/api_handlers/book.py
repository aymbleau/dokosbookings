from datetime import datetime, timedelta
from math import ceil
from typing import TYPE_CHECKING, Literal

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, escape_html, get_start_of_week_index, get_time, getdate, sbool
from frappe.utils.data import get_datetime
from webshop.webshop.shopping_cart.cart import get_party, update_cart

# Booking Availability Slot day name → Python date.weekday() index (Mon=0 … Sun=6).
_WEEKDAY_NAME_TO_PY = {
	"Monday": 0,
	"Tuesday": 1,
	"Wednesday": 2,
	"Thursday": 3,
	"Friday": 4,
	"Saturday": 5,
	"Sunday": 6,
}

from bookings.bookings.doctype.booking_badge.booking_badge import get_user_badges
from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource
from bookings.ui.utils import normalize_utc_to_system

# Booking Availability Slot day name → Python date.weekday() index (Mon=0 … Sun=6).
_WEEKDAY_NAME_TO_PY = {
	"Monday": 0,
	"Tuesday": 1,
	"Wednesday": 2,
	"Thursday": 3,
	"Friday": 4,
	"Saturday": 5,
	"Sunday": 6,
}

if TYPE_CHECKING:
	from webshop.webshop.doctype.website_item.website_item import WebsiteItem

	from bookings.bookings.doctype.booking_settings.booking_settings import BookingSettings


@frappe.whitelist()
def book_new_slot(
	web_item: str | None,
	start: str,
	end: str,
	uom: str,
	with_credits: bool | str | int = False,
	skip_cart: bool | str | int = 0,
	all_day: bool | str | int = 0,
	quantity: int | str = 1,
	extras: dict | None = None,
	**kwargs,
):
	# The resource API legitimately returns website_item = None, so the frontend
	# pickers post web_item=None. Short-circuit to a clear error instead of letting
	# the Website Item lookup below raise an opaque DoesNotExist / "Not Published".
	# See dokos/bookings#183. Keep this guard if book_new_slot is ever refactored.
	if not web_item:
		frappe.throw(_("Booking resource not found"))

	start = normalize_utc_to_system(start)  # type: ignore
	end = normalize_utc_to_system(end)  # type: ignore

	quantity = cint(quantity) or 1
	add_to_cart = True
	skip_cart = sbool(skip_cart)
	with_credits = sbool(with_credits)
	all_day = sbool(all_day)

	conversion = _get_uom_conversion(uom)

	try:
		if frappe.db.exists("Website Item", web_item):
			website_item: "WebsiteItem" = frappe.get_doc("Website Item", web_item)  # type: ignore
		else:
			website_item: "WebsiteItem" = frappe.get_doc("Website Item", {"item_code": web_item})  # type: ignore

		if not website_item.published:
			frappe.throw(frappe._("Not Published"))

		check_badges(website_item.name)

		# When Fixed Calendar Weeks is enabled, a "week" UOM is billed per fixed
		# calendar week, like a month per calendar month (issue #182): snap onto
		# whole weeks so the weekly rate can't apply to a partial range, bill the
		# whole week(s), and span the price's open-hours window (e.g. Mon 09:00 →
		# Fri 18:00) so the booking doesn't cover the closed weekend. Other UOMs —
		# and Week when the option is off — keep the duration-based quantity.
		if conversion and conversion.target_type == "Week" and _fixed_calendar_weeks_enabled():
			resource = _booking_resource(website_item.name)
			start, end, quantity, all_day = _resolve_week_booking(resource, uom, start, end, conversion)
		elif q := _get_quantity_based_on_slot_duration(start, end, conversion):
			quantity = q

		# When Fixed Calendar Weeks is enabled, a "week" UOM is billed per fixed
		# calendar week, like a month per calendar month (issue #182): snap onto
		# whole weeks so the weekly rate can't apply to a partial range, bill the
		# whole week(s), and span the price's open-hours window (e.g. Mon 09:00 →
		# Fri 18:00) so the booking doesn't cover the closed weekend. Other UOMs —
		# and Week when the option is off — keep the duration-based quantity.
		if conversion and conversion.target_type == "Week" and _fixed_calendar_weeks_enabled():
			start, end, quantity, all_day = _resolve_week_booking(resource, uom, start, end, conversion)
		elif q := _get_quantity_based_on_slot_duration(start, end, conversion):
			quantity = q

		status = "In cart"
		if skip_cart:
			# Frontend wants to skip cart
			if website_item.can_skip_cart(uom=uom):
				# ...and is allowed to.
				status = "Confirmed"
				add_to_cart = False
				with_credits = False  # Don't deduct credits if free

		party = get_party()

		params = {
			"doctype": "Resource Booking",
			"item": website_item.item_code,
			"starts_on": start,
			"ends_on": end,
			"user": frappe.session.user,
			"party_type": party.doctype if party else None,
			"party_name": party.name if party else None,
			"status": status,
			"all_day": all_day,
			"uom": uom,
			"sync_with_google_calendar": frappe.db.get_single_value(
				"Booking Settings", "sync_with_google_calendar"
			),
			"deduct_booking_credits": with_credits,
		}

		doc = frappe.get_doc(params)
		doc.flags.from_portal = True
		custform_apply_extras(doc, extras, website_item.name)  # type: ignore
		doc.insert(ignore_permissions=True)

		if add_to_cart:
			update_cart(website_item.item_code, quantity or 1, uom=uom, booking=doc.name)
		return doc.name
	except Exception:
		if frappe.conf.developer_mode:
			raise

		frappe.log_error()
		frappe.throw(frappe._("New resource booking error"))




@frappe.whitelist()
def book_long_slot(
	web_item: str,
	start_date: str,
	uom: str,
	count: int = 1,
	quantity: int = 1,
	skip_cart: bool = False,
):
	# Clean-up parameters
	count = cint(count) or 1
	quantity = cint(quantity) or 1
	skip_cart = bool(cint(skip_cart))

	start = getdate(start_date)
	if not start:
		return frappe.throw(frappe._("Invalid Start Date"))

	# Validate chosen UOM
	conversion = _get_uom_conversion(uom)
	if not conversion:
		# The UOM was not found
		return frappe.throw(f"Invalid UOM: {uom!r}")

	# Ensure count is multiple of conversion factor
	if (count % conversion.value) != 0:
		return frappe.throw(
			f"Invalid Count: got {count!r} expected multiple of {conversion.value!r} [error code: {conversion!r}]"
		)
	final_quantity = quantity * (count // conversion.value)

	if conversion.target_type == "Minute":
		return frappe.throw(f"Invalid UOM: {uom!r}, should be Day, Week, Month or Year")

	start, end = get_period_for_date(start, conversion.target_type, count)

	return book_new_slot(
		web_item=web_item,
		start=start.isoformat(),
		end=end.isoformat(),
		uom=uom,
		count=count,
		quantity=final_quantity,
		all_day=1,
		skip_cart=skip_cart,
	)


def get_period_for_date(date, period: Literal["Day", "Week", "Month", "Year"], count: int):
	"""
	Returns a period start and end date for a given date.
	The given date is included in the period.
	"""
	period_start = getdate(date)

	if not period_start:
		raise ValueError("Invalid date")

	if count < 1:
		raise ValueError("Invalid count")

	period_end = period_start

	# Ensure start of period is correct
	if period == "Day":
		# do nothing to start date
		period_end = add_to_date(period_start, days=count)
	elif period == "Week":
		period_start = get_start_of_week(period_start)
		period_end = add_to_date(period_start, days=7 * count) + timedelta(days=-1)
	elif period == "Month":
		period_start = period_start.replace(day=1)
		period_end = add_to_date(period_end, months=count).replace(day=1) + timedelta(days=-1)
	elif period == "Year":
		period_start = period_start.replace(month=1, day=1)
		period_end = add_to_date(period_end, years=count).replace(month=1, day=1) + timedelta(days=-1)
	else:
		raise ValueError("Invalid period")

	return period_start, period_end


def get_start_of_week(date):
	"""Return the first day of the calendar week containing ``date``.

	Honors the "First Day of the Week" System Setting so the start-of-week
	matches everywhere (front-end picker, period boundaries, week snapping).
	"""
	day = getdate(date)
	sow = get_start_of_week_index() - 1
	days_till_start = (14 + day.weekday() - sow) % 7
	return getdate(add_to_date(day, days=-days_till_start))


def _snap_to_calendar_weeks(start, end, week_multiple=1):
	"""Snap an arbitrary ``[start, end)`` range onto whole calendar weeks.

	Returns ``(week_start, week_end)`` datetimes at midnight with ``week_end``
	exclusive, spanning at least one billing period. ``week_multiple`` is the
	number of weeks in one UOM unit (e.g. 2 for a fortnight); the span is rounded
	up to a whole number of those periods so the quantity never comes out
	fractional. Used to enforce that a "week" UOM booking covers entire weeks.
	"""
	week_multiple = max(1, int(week_multiple or 1))
	week_start = get_start_of_week(start)
	span_weeks = max(1, ceil((getdate(end) - week_start).days / 7))
	weeks = ceil(span_weeks / week_multiple) * week_multiple
	week_end = getdate(add_to_date(week_start, days=7 * weeks))
	return get_datetime(week_start), get_datetime(week_end)


def _resolve_week_booking(resource, uom, start, end, conversion):
	"""Shape a Week-UOM booking.

	Snaps ``[start, end)`` onto whole calendar weeks, bills one unit per week
	(``value`` weeks per unit), and spans the price's open-hours window instead of
	midnight-to-midnight. Returns ``(starts_on, ends_on, quantity, all_day)``.
	Falls back to the whole midnight-to-midnight week (all-day) when the price
	exposes no availability calendar.
	"""
	week_start, week_end = _snap_to_calendar_weeks(start, end, conversion.value)
	weeks = max(1, round((getdate(week_end) - getdate(week_start)).days / 7))
	quantity = max(1, weeks // max(1, int(conversion.value or 1)))

	window = _availability_window(resource, uom, getdate(week_start), weeks)
	if window:
		return window[0], window[1], quantity, 0
	return week_start, week_end, quantity, 1


def _availability_window(resource, uom, week_start, weeks):
	"""``(start_dt, end_dt)`` covering the open days/hours of the UOM's availability
	calendar across ``weeks`` weeks from ``week_start`` (a date), or None when the
	price has no availability calendar or slots.

	Runs from the first open day of the first week at its earliest slot start to
	the last open day of the last week at its latest slot end.
	"""
	calendar = next(
		(p.availability for p in resource.prices if p.uom == uom and p.get("availability")),
		None,
	)
	if not calendar:
		return None

	slots = frappe.get_all(
		"Booking Availability Slot",
		filters={"parent": calendar},
		fields=["day", "start_time", "end_time"],
	)

	# Per weekday index: earliest slot start and latest slot end.
	hours_by_weekday: dict[int, tuple] = {}
	for slot in slots:
		idx = _WEEKDAY_NAME_TO_PY.get(slot.day)
		if idx is None:
			continue
		start_time, end_time = get_time(slot.start_time), get_time(slot.end_time)
		earliest, latest = hours_by_weekday.get(idx, (start_time, end_time))
		hours_by_weekday[idx] = (min(earliest, start_time), max(latest, end_time))

	# Offsets from week_start (0 … 6) that land on an open weekday.
	open_offsets = [o for o in range(7) if (week_start + timedelta(days=o)).weekday() in hours_by_weekday]
	if not open_offsets:
		return None

	first_day = week_start + timedelta(days=open_offsets[0])
	last_day = week_start + timedelta(days=(weeks - 1) * 7 + open_offsets[-1])
	return (
		get_datetime(datetime.combine(first_day, hours_by_weekday[first_day.weekday()][0])),
		get_datetime(datetime.combine(last_day, hours_by_weekday[last_day.weekday()][1])),
	)


def check_badges(website_item):
	if not frappe.db.exists("DocType", "Booking Resource"):
		return

	resource_name = frappe.db.get_value("Booking Resource", {"website_item": website_item})
	if not resource_name:
		return

	resource = frappe.get_cached_doc("Booking Resource", resource_name)
	if resource_badges := [b.badge_type for b in resource.badges]:
		user_badges = get_user_badges(frappe.session.user)

		if diff := list(set(resource_badges) - set(user_badges)):
			# Badge names are escaped inside _format_missing_badges_message.
			frappe.throw(
				_format_missing_badges_message(diff, resource.route),
				title=_("Badge required"),
				allow_dangerous_html=True,
			)


def _format_missing_badges_message(missing: list[str], resource_route: str | None) -> str:
	"""Build a user-facing message listing the missing badges and pointing to the resource page.

	The resource page exposes per-badge "how to obtain" dialogs — we don't duplicate that
	content here. The caller must pass ``allow_dangerous_html=True`` to ``frappe.throw``.
	"""
	badge_list = ", ".join(f"<b>{escape_html(b)}</b>" for b in missing)
	if resource_route:
		link = f'<a href="/{escape_html(resource_route)}">{_("the resource page")}</a>'
		return _(
			"You need the following badges to book this resource: {0}. See {1} for how to obtain them."
		).format(badge_list, link)
	return _("You need the following badges to book this resource: {0}.").format(badge_list)


def _fixed_calendar_weeks_enabled():
	return cint(frappe.db.get_single_value("Booking Settings", "fixed_calendar_weeks"))


def _get_uom_conversion(uom):
	"""Return the UOM conversion info (target type + factor) for ``uom``, or None."""
	booking_settings: "BookingSettings" = frappe.get_cached_doc("Booking Settings")  # type: ignore
	for info in booking_settings.get_uom_infos().values():
		if info.from_uom == uom:
			return info
	return None


def _get_quantity_based_on_slot_duration(start, end, conversion):
	n_long_periods = 0
	delta: timedelta = get_datetime(end) - get_datetime(start)  # type: ignore
	if conversion:
		if conversion.target_type == "Minute":
			n_long_periods = 0
		elif conversion.target_type == "Day":
			n_long_periods = delta / timedelta(days=conversion.value)
		elif conversion.target_type == "Week":
			n_long_periods = delta / timedelta(weeks=conversion.value)
		else:
			pass  # frappe.throw("TODO")
	else:
		n_long_periods = 0
	# Adjust quantity to be multiple of number of days/weeks/months
	if n_long_periods:
		return n_long_periods


def custform_apply_extras(doc, extras: dict | None, website_item_name: str):
	resource: BookingResource = frappe.get_cached_doc(
		"Booking Resource", dict(website_item=website_item_name)
	)  # type: ignore
	if not extras:
		return
	valid_fields = custform_get_valid_custom_fields(
		resource,
		only_fieldnames=set(extras.keys()),
		fields=["fieldname"],
	)
	for field in valid_fields:
		value = extras.get(field.fieldname)
		doc.set(field.fieldname, value)


def custform_get_valid_custom_fields(
	resource: BookingResource,
	*,
	fields: list[str] | set[str],
	only_fieldnames: set[str] | None = None,
) -> list[frappe._dict]:
	valid_field_map = {x.custom_field: x for x in resource.custom_fields}
	if not valid_field_map:
		return []
	filters: dict = {"name": ("in", list(valid_field_map.keys()))}
	if only_fieldnames:
		filters["fieldname"] = ("in", only_fieldnames)
	fields = set(fields) | {"name"}  # type: ignore
	results: list[frappe._dict] = frappe.db.get_values("Custom Field", filters, list(fields), as_dict=True)  # type: ignore
	results_map = {r.name: r for r in results}
	output = []
	for field_id, vf in valid_field_map.items():
		if field := results_map.get(field_id):
			field.reqd = vf.reqd or field.reqd  # ensure mandatory
			field.label = vf.label or field.label
			output.append(field)
	return output  # type: ignore


def custform_get_custom_fields(resource: BookingResource):
	valid_fields = custform_get_valid_custom_fields(
		resource,
		fields=[
			"fieldname",
			"label",
			"fieldtype",
			"reqd",
			"options",
		],
	)
	return valid_fields
