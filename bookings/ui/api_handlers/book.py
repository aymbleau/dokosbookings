from datetime import timedelta
from typing import TYPE_CHECKING, Literal

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, escape_html, get_start_of_week_index, getdate, sbool
from frappe.utils.data import get_datetime
from webshop.webshop.shopping_cart.cart import get_party, update_cart

from bookings.bookings.doctype.booking_badge.booking_badge import (
	get_badge_grant_routes_bulk,
	get_user_badges,
)
from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource
from bookings.ui.utils import normalize_utc_to_system

if TYPE_CHECKING:
	from webshop.webshop.doctype.website_item.website_item import WebsiteItem

	from bookings.bookings.doctype.booking_settings.booking_settings import BookingSettings


@frappe.whitelist()
def book_new_slot(
	web_item: str,
	start: str,
	end: str,
	uom: str,
	with_credits=False,
	skip_cart=0,
	all_day=0,
	quantity=1,
	extras=None,
	**kwargs,
):
	start = normalize_utc_to_system(start)  # type: ignore
	end = normalize_utc_to_system(end)  # type: ignore

	quantity = cint(quantity) or 1
	add_to_cart = True
	skip_cart = sbool(skip_cart)
	with_credits = sbool(with_credits)
	all_day = sbool(all_day)

	if q := _get_quantity_based_on_slot_duration(start, end, uom):
		quantity = q

	try:
		if frappe.db.exists("Website Item", web_item):
			website_item: "WebsiteItem" = frappe.get_doc("Website Item", web_item)  # type: ignore
		else:
			website_item: "WebsiteItem" = frappe.get_doc("Website Item", {"item_code": web_item})  # type: ignore

		if not website_item.published:
			frappe.throw(frappe._("Not Published"))

		check_badges(website_item.name)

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
	booking_settings: "BookingSettings" = frappe.get_cached_doc("Booking Settings")  # type: ignore
	uom_infos = booking_settings.get_uom_infos()
	conversion = None
	for info in uom_infos.values():
		if info.from_uom == uom:
			conversion = info
			break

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
		# monday - monday
		sow = get_start_of_week_index() - 1
		days_after_monday = period_start.weekday()
		days_till_start = (14 + days_after_monday - sow) % 7
		period_start = add_to_date(period_start, days=-days_till_start)  # Ensure day is start of week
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
			# All user-controlled values are escaped in _format_missing_badges_message.
			frappe.throw(
				_format_missing_badges_message(diff),
				title=_("Badge required"),
				allow_dangerous_html=True,
			)


def _format_missing_badges_message(missing: list[str]) -> str:
	"""Build a user-facing message listing each missing badge with how to obtain it.

	The message is HTML so the Frappe modal renders the links as clickable. The caller
	must pass ``allow_dangerous_html=True`` to ``frappe.throw``/``msgprint``. All
	user-controlled values (badge names, course/event titles, URLs) are escaped.
	"""
	from frappe.utils import format_datetime

	intro = _("In order to book this resource you need the following badges:")
	routes_by_badge = get_badge_grant_routes_bulk(missing)
	items = []
	for badge_type in missing:
		routes = routes_by_badge.get(badge_type) or {"lms_course": None, "upcoming_events": []}
		safe_badge = escape_html(badge_type)

		sub_items: list[str] = []
		if course := routes.get("lms_course"):
			label = _('Take the course "{0}"').format(escape_html(course["title"]))
			sub_items.append(f'<li><a href="{escape_html(course["url"])}">{label}</a></li>')
		for event in routes["upcoming_events"]:
			subject = escape_html(event.get("subject") or event.get("name"))
			label = _('Attend "{0}"').format(subject)
			if starts_on := event.get("starts_on"):
				label += f" — {escape_html(format_datetime(starts_on))}"
			if event.get("route"):
				sub_items.append(f'<li><a href="/{escape_html(event["route"])}">{label}</a></li>')
			else:
				sub_items.append(f"<li>{label}</li>")

		if sub_items:
			items.append(f"<li><b>{safe_badge}</b><ul>{''.join(sub_items)}</ul></li>")
		else:
			items.append(f"<li><b>{safe_badge}</b></li>")

	return intro + "<ul>" + "".join(items) + "</ul>"


def _get_quantity_based_on_slot_duration(start, end, uom):
	booking_settings: "BookingSettings" = frappe.get_cached_doc("Booking Settings")  # type: ignore
	uom_infos = booking_settings.get_uom_infos()
	conversion = None
	for info in uom_infos.values():
		if info.from_uom == uom:
			conversion = info
			break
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
