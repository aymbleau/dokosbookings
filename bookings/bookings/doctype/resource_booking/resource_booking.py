# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import calendar
import datetime
import json
from collections.abc import Iterable
from datetime import timedelta
from functools import cached_property
from typing import TYPE_CHECKING, TypedDict

import frappe
from erpnext.accounts.party import get_party_account_currency
from erpnext.controllers.website_list_for_contact import get_customers_suppliers
from erpnext.setup.utils import get_exchange_rate
from frappe import _
from frappe.desk.calendar import process_recurring_events
from frappe.integrations.doctype.google_calendar.google_calendar import (
	format_date_according_to_google_calendar,
	get_google_calendar_object,
	get_timezone_naive_datetime,
)
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc
from frappe.utils import (
	add_days,
	add_to_date,
	cint,
	date_diff,
	flt,
	format_duration,
	get_datetime,
	get_time,
	getdate,
	is_desk,
	now,
	now_datetime,
	sbool,
	time_diff_in_minutes,
)
from frappe.utils.deprecations import deprecated
from googleapiclient.errors import HttpError

from bookings.bookings.doctype.booking_availability.booking_availability import (
	AvailabilityExceptionEngine,
)
from bookings.bookings.doctype.booking_credit.booking_credit import get_booking_credit_types_for_resource
from bookings.bookings.utils.customer import get_linked_customers

if TYPE_CHECKING:
	from collections.abc import Callable
	from typing import TypeVar

	from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice
	from erpnext.selling.doctype.quotation.quotation import Quotation
	from erpnext.selling.doctype.sales_order.sales_order import SalesOrder
	from frappe.contacts.doctype.contact.contact import Contact

	from bookings.bookings.doctype.booking_resource.booking_resource import BookingResource

	class schedule_line_t(TypedDict):
		start_time: str
		end_time: str
		day: str
		whole: bool | None  # Ignore the duration of the UOM and fill the full schedule line with a single slot.

	class availability_t(TypedDict):
		type: str
		calendar: list[schedule_line_t]
		name: str | None
		minimum_duration_in_seconds: int | None  # Minimal duration of a slot in seconds.
		minimum_notice_in_seconds: int  # Minimum delay between now and the booking start.
		maximum_notice_in_seconds: int  # Maximum delay between now and the booking start. 0 = unlimited.

	class prepared_schedule_line_t(TypedDict):
		start: datetime.datetime
		end: datetime.datetime
		whole: bool | None
		base_start: datetime.datetime

	T = TypeVar("T")


def util_split_list(items: "list[T]", condition: "Callable[[T], bool]") -> "tuple[list[T], list[T]]":
	"""
	Splits a list into two lists based on a condition.
	Similar to:
	```py
	left = [item for item in items if not condition(item)]
	right = [item for item in items if condition(item)]
	```
	"""
	items_no, items_yes = [], []
	for item in items:
		(items_yes if condition(item) else items_no).append(item)
	return items_no, items_yes


class BookingException(frappe.ValidationError):
	@classmethod
	def throw(cls, *args, **kwargs):
		if is_desk():
			cls.throw_desk(*args, **kwargs)
		else:
			cls.throw_website(*args, **kwargs)

	@classmethod
	def throw_website(cls, *args, **kwargs):
		raise cls(*args, **kwargs)

	@classmethod
	def throw_desk(cls, *args, **kwargs):
		raise cls(*args, **kwargs)


class ExceptionBookingOverlap(BookingException):
	@classmethod
	def overlaps_to_html(cls, overlaps: list):
		from frappe.utils import get_link_to_form

		conflicts_str = "<br/><br/>"
		conflicts_str += "<h3>" + _("Existing Bookings") + "</h3>"
		conflicts_str += "<ul>"
		shown = set()
		for overlap in overlaps:
			dt, name = overlap.get("doctype"), overlap.get("name")
			if (dt, name) in shown:
				continue
			shown.add((dt, name))
			link = get_link_to_form(dt, name)
			conflicts_str += f"<li>{link}</li>"
		conflicts_str += "</ul>"
		return conflicts_str

	@classmethod
	def throw_website(cls, doc: "ResourceBooking", overlaps: list):
		frappe.throw(_("This slot is no longer bookable."), exc=cls)

	@classmethod
	def throw_desk(cls, doc: "ResourceBooking", overlaps: list):
		msg = _(
			"An existing resource booking or subscription for this item is overlapping with this document. Please change its dates to save it, or change your settings in Booking Settings."
		)

		msg = msg + cls.overlaps_to_html(overlaps)
		frappe.throw(msg, exc=cls)


class ExceptionTooManyBookings(ExceptionBookingOverlap):
	@classmethod
	def throw_website(cls, doc: "ResourceBooking", overlaps: list):
		frappe.throw(_("This slot is no longer bookable."), exc=cls)

	@classmethod
	def throw_desk(cls, doc: "ResourceBooking", overlaps: list):
		frappe.throw(
			_("The maximum number of simultaneous bookings allowed for this item has been reached.")
			+ cls.overlaps_to_html(overlaps),
			exc=cls,
		)


class ResourceBooking(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		all_day: DF.Check
		amended_from: DF.Link | None
		booking_resource: DF.Link
		color: DF.Color | None
		deduct_booking_credits: DF.Check
		ends_on: DF.Datetime
		event: DF.Link | None
		google_calendar: DF.Link | None
		google_calendar_event_id: DF.SmallText | None
		google_calendar_id: DF.Data | None
		item: DF.Link | None
		naming_series: DF.Literal["STO-BOOK-.YYYY.-"]
		notes: DF.SmallText | None
		parent_resource_booking: DF.Link | None
		party_name: DF.DynamicLink | None
		party_type: DF.Link | None
		repeat_this_event: DF.Check
		repeat_till: DF.Date | None
		resource_group: DF.Link | None
		rrule: DF.SmallText | None
		starts_on: DF.Datetime
		status: DF.Literal["In cart", "Not confirmed", "Confirmed", "Cancelled"]
		sync_with_google_calendar: DF.Check
		title: DF.Data | None
		uom: DF.Link | None
		user: DF.Link | None
	# end: auto-generated types

	def before_insert(self):
		if self.parent_resource_booking:
			self.google_calendar = self.google_calendar_id = None

	def validate(self):
		self.set_title()

		if self.sync_with_google_calendar and not self.google_calendar:
			self.google_calendar = frappe.db.get_value(
				"Booking Resource", self.booking_resource, "google_calendar"
			)  # type: ignore

		if self.google_calendar and not self.google_calendar_id:
			self.google_calendar_id = frappe.db.get_value(
				"Google Calendar", self.google_calendar, "google_calendar_id"
			)  # type: ignore

		if isinstance(self.rrule, list) and len(self.rrule) > 1:
			self.rrule = self.rrule[0]

		if get_datetime(self.starts_on) > get_datetime(self.ends_on):  # type: ignore
			frappe.throw(_("Please make sure the end time is greater than the start time"))

		self.check_booking_notice()

		if not self.color:
			self.color = frappe.db.get_value("Booking Resource", self.booking_resource, "calendar_color")  # type: ignore

		if not (self.party_type and self.party_name) and self.user:
			self.party_type, self.party_name = get_corresponding_party(self.user)

		self.check_overlaps()

	def check_booking_notice(self):
		"""Enforce the minimum/maximum notice configured on the Booking Availability.

		Reuses `Booking Settings.role_allowed_to_skip_cart` for the exemption — that role already
		identifies staff who create bookings on behalf of clients, which is the same audience that
		needs to override notice windows.

		Only enforced on insert. Rescheduling an existing booking does not re-check notice.
		"""
		if not self.is_new():
			return
		skip_role = frappe.db.get_single_value("Booking Settings", "role_allowed_to_skip_cart")
		if skip_role and skip_role in frappe.get_roles():
			return

		availability = get_availability(self.booking_resource, self.uom)
		min_notice = cint(availability.get("minimum_notice_in_seconds"))
		max_notice = cint(availability.get("maximum_notice_in_seconds"))
		if not (min_notice or max_notice):
			return

		starts_on = get_datetime(self.starts_on)
		now_dt = now_datetime()

		if min_notice and starts_on < now_dt + timedelta(seconds=min_notice):
			frappe.throw(
				_("This resource requires a minimum notice of {0} before booking.").format(
					format_duration(min_notice)
				)
			)
		if max_notice and starts_on > now_dt + timedelta(seconds=max_notice):
			frappe.throw(
				_("This resource cannot be booked more than {0} in advance.").format(
					format_duration(max_notice)
				)
			)

	def check_overlaps(self):
		overlapping_bookings = self.get_overlapping_bookings()
		overlapping_subscriptions = self.get_overlapping_subscriptions()
		overlaps = overlapping_bookings + overlapping_subscriptions

		# Split overlaps into repeating and non-repeating in a single line of code using functools
		non_repeating_overlaps, repeating_overlaps = util_split_list(
			overlaps, lambda x: x.get("repeat_this_event", False)
		)

		overlaps = non_repeating_overlaps
		self_start = get_datetime(self.starts_on)
		self_end = get_datetime(self.ends_on)
		for rep in repeating_overlaps:
			# Transform the recurring event into a list of instances
			# Note that the starting timestamp for the processing is the 00:00 of the day of the current booking (self)
			# NOTE: Only events that start on the same day as the current booking are considered for overlap.
			# TODO: Handle the case where the recurring event starts 1 day or more before the current booking.
			# Example: A recurring event that starts at 23:00 on the day before the current booking.

			time_window = (self_start.date(), self.ends_on)
			recurring = list(process_recurring_events(rep, *time_window, "starts_on", "ends_on", "rrule"))

			# If the recurring event does not have any instances in the time window, at least keep the original event.
			if not recurring:
				recurring = [rep]

			def filt(other: dict):
				"""Filter out instances of the recurring event that do not overlap with the current event."""
				other_start = get_datetime(other.get("starts_on"))
				other_end = get_datetime(other.get("ends_on"))
				return (other_start < self_end) and (other_end > self_start)

			recurring = [other for other in recurring if filt(other)]
			if recurring:
				overlaps.extend(recurring)

		# Process the overlaps, which is a list of existing documents that overlap with the current booking.
		if not overlaps:
			# It is always possible to book an item if there are no overlaps.
			return

		# Get the number of simultaneous bookings allowed for this item.
		simultaneous_bookings_allowed = 0
		if frappe.db.get_single_value("Booking Settings", "enable_simultaneous_booking"):
			# If simultaneous bookings are enabled, get the number of simultaneous bookings allowed for this item.
			simultaneous_bookings_allowed = cint(
				frappe.db.get_value(
					"Booking Resource", self.booking_resource, "simultaneous_bookings_allowed"
				)  # type: ignore
			)

		# Get if overlaps are disallowed for desk users
		no_overlap_per_item = frappe.db.get_single_value("Booking Settings", "no_overlap_per_item")

		# At this point, there are overlaps, so we need to check if there are too many bookings.

		if no_overlap_per_item or not is_desk():
			if simultaneous_bookings_allowed <= 0:
				# Overlaps are not allowed, and there is already a booking/subscription.
				ExceptionBookingOverlap.throw(self, overlaps)
			elif len(overlaps) >= simultaneous_bookings_allowed:
				# There would be too many bookings if we allowed this one.
				ExceptionTooManyBookings.throw(self, overlaps)
		else:
			if len(overlaps) >= simultaneous_bookings_allowed:
				# NOTE: This always run for simultaneous_bookings_allowed=0
				frappe.publish_realtime("booking_overlap")

	def get_overlapping_bookings(self):
		from pypika import Criterion
		from pypika import functions as fn

		if not self.booking_resource:
			return []

		IB = frappe.qb.DocType("Resource Booking")
		# https://stackoverflow.com/questions/13390333/two-rectangles-intersection
		booking_resource = (
			self.booking_resource if isinstance(self.booking_resource, str) else self.booking_resource.name
		)

		# Build status exclusion list based on setting
		excluded_statuses = ["Cancelled"]
		if not frappe.db.get_single_value("Booking Settings", "not_confirmed_bookings_block_slot"):
			excluded_statuses.append("Not confirmed")

		query = (
			frappe.qb.select(IB.name, IB.repeat_this_event, IB.rrule, IB.starts_on, IB.ends_on)
			.from_(IB)
			.where(
				Criterion.all(
					[
						IB.name != self.name,
						IB.booking_resource == booking_resource,
						IB.status.notin(excluded_statuses),
					]
				)
			)
			.where(
				Criterion.any(
					[
						(IB.starts_on < self.ends_on) & (IB.ends_on > self.starts_on),
						# Check overlaps with recurring events.
						# TODO: Check overlaps with other events when this booking (self) is recurring.
						(IB.starts_on < self.ends_on)
						& (IB.repeat_this_event == 1)
						& (fn.Coalesce(IB.repeat_till, "9999-01-01") > self.starts_on),
					]
				)
			)
		)
		return [{"doctype": "Resource Booking", **booking} for booking in query.run(as_dict=True)]

	def get_overlapping_subscriptions(self):
		from pypika import Criterion
		from pypika import functions as fn

		if not self.booking_resource:
			return []

		Subscription = frappe.qb.DocType("Subscription")
		SubscriptionPlanDetail = frappe.qb.DocType("Subscription Plan Detail")
		start_field = fn.Coalesce(SubscriptionPlanDetail.from_date, Subscription.start, "0000-00-00")
		end_field = fn.Coalesce(SubscriptionPlanDetail.to_date, Subscription.cancellation_date, "9999-01-01")
		booking_resource = (
			self.booking_resource if isinstance(self.booking_resource, str) else self.booking_resource.name
		)
		query = (
			frappe.qb.select(Subscription.name)
			.from_(Subscription)
			.join(SubscriptionPlanDetail)
			.on(
				Criterion.all(
					[
						Subscription.name == SubscriptionPlanDetail.parent,
						SubscriptionPlanDetail.parenttype == "Subscription",
					]
				)
			)
			.where(
				Criterion.all(
					[
						start_field < self.ends_on,
						end_field > self.starts_on,
						SubscriptionPlanDetail.booked_item == booking_resource,
					]
				)
			)
			.limit(1)
		)
		return [{"doctype": "Subscription", "name": sub[0]} for sub in query.run()]

	def set_title(self):
		if not self.meta.get_field("title").hidden:
			return

		# Preserve title of events pulled from Google Calendar
		if getattr(self.flags, "pulled_from_google_calendar", False) and self.title:
			return

		if not self.title:
			prefix = ""
			if self.user:
				prefix = frappe.db.get_value("User", self.user, "full_name") or self.user
			elif self.party_name and self.party_type:
				prefix = frappe.get_doc(self.party_type, self.party_name).get_title() or ""

			resource = self.booking_resource or ""
			if prefix and resource:
				self.title = f"{prefix} - {resource}"
			else:
				self.title = prefix or resource

	def set_status(self, status):
		self.db_set("status", status, update_modified=True, notify=True)

		gcalendar_method = (
			delete_event_in_google_calendar if status == "Cancelled" else update_event_in_google_calendar
		)
		gcalendar_method(self)

		for child in frappe.get_all(
			"Resource Booking", filters=dict(parent_resource_booking=self.name), pluck="name"
		):
			child = frappe.get_doc("Resource Booking", child)
			child.set_status(status)
			gcalendar_method(child)

	def on_update(self):
		if not self.parent_resource_booking:
			self.synchronize_child_bookings()

	def synchronize_child_bookings(self):
		from collections import defaultdict

		linked_resources = frappe.get_all(
			"Booking Resource Linked Resource",
			filters={"parent": self.booking_resource, "parenttype": "Booking Resource"},
			fields=["booking_resource", "qty"],
		)
		linked_map = {lr.booking_resource: int(lr.qty) for lr in linked_resources}

		existing_children = frappe.get_all(
			"Resource Booking",
			filters={"parent_resource_booking": self.name},
			fields=["name", "booking_resource"],
		)
		children_by_resource = defaultdict(list)
		for child in existing_children:
			children_by_resource[child.booking_resource].append(child.name)

		# Cache item codes to avoid repeated DB lookups
		item_cache = {}
		for resource in set(list(linked_map.keys()) + list(children_by_resource.keys())):
			item_cache[resource] = frappe.db.get_value("Booking Resource", resource, "item")

		if not linked_map:
			# No linked resources: propagate updates to existing children (e.g. time changes)
			for resource, names in children_by_resource.items():
				for childname in names:
					self._update_child_booking(resource, item_cache.get(resource), childname)
			return

		for resource, qty in linked_map.items():
			existing = children_by_resource.pop(resource, [])
			# Update existing up to qty
			for childname in existing[:qty]:
				self._update_child_booking(resource, item_cache.get(resource), childname)
			# Create missing
			for _i in range(qty - len(existing)):
				self._update_child_booking(resource, item_cache.get(resource))
			# Cancel excess (qty was reduced)
			for childname in existing[qty:]:
				res: ResourceBooking = frappe.get_doc("Resource Booking", childname)
				res.set_status("Cancelled")

		# Cancel orphaned children whose resource was removed from linked resources
		for _resource, names in children_by_resource.items():
			for childname in names:
				res: ResourceBooking = frappe.get_doc("Resource Booking", childname)
				res.set_status("Cancelled")

	def _update_child_booking(self, booking_resource, item, childname=None):
		if childname:
			child = frappe.get_doc("Resource Booking", childname)
		else:
			child = frappe.new_doc("Resource Booking")

		child.update(
			{
				key: value
				for key, value in frappe.copy_doc(self).as_dict().items()
				if (value is not None and not key.startswith("__"))
			}
		)
		child.booking_resource = booking_resource
		child.item = item
		child.parent_resource_booking = self.name
		child.flags.ignore_permissions = True
		child.save()

	def credits_have_been_deducted(self):
		return bool(
			frappe.db.get_all(
				"Booking Credit Usage", filters={"resource_booking": self.name, "docstatus": 1}, limit=1
			)
		)

	def get_deducted_credits(self):
		return sum(
			frappe.db.get_all(
				"Booking Credit Usage",
				filters={"resource_booking": self.name, "docstatus": 1},
				pluck="quantity",
			)
		)

	def can_be_cancelled(self):
		if self.status == "Cancelled":
			return False

		if not frappe.db.get_single_value("Booking Settings", "allow_event_cancellation"):
			return False

		cancellation_delay = cint(frappe.db.get_single_value("Booking Settings", "cancellation_delay"))
		if time_diff_in_minutes(self.starts_on, now_datetime()) < (cancellation_delay / 60):
			return False

		return True

	def cancel_appointment(self, ignore_links=False):
		if ignore_links:
			self.flags.ignore_links = True

		# Check that the user is allowed to cancel the appointment
		allow_event_cancellation = frappe.db.get_single_value("Booking Settings", "allow_event_cancellation")
		if not allow_event_cancellation:
			return frappe.throw("Resource Booking cancellation is not allowed")

		if self.status == "Cancelled":
			return frappe.throw("Resource Booking already cancelled")

		# Cancellation delay is in seconds
		cancellation_delay = cint(frappe.db.get_single_value("Booking Settings", "cancellation_delay"))
		if time_diff_in_minutes(self.starts_on, now_datetime()) < (cancellation_delay / 60):
			formatted_duration = frappe.format(cancellation_delay, "Duration")
			return frappe.throw(
				_("Cancellation is only possible up to {0} before the start of the booking").format(
					formatted_duration
				)
			)

		if self.deduct_booking_credits and frappe.db.get_single_value("Booking Settings", "refund_credit"):
			self.refund_credit()

		self.set_status("Cancelled")

	def refund_credit(self):
		for bcu in frappe.db.get_all(
			"Booking Credit Usage", filters={"resource_booking": self.name, "docstatus": 1}
		):
			doc = frappe.get_doc("Booking Credit Usage", bcu.name)
			doc.flags.ignore_permissions = True
			doc.cancel()

	@frappe.whitelist()
	def end_now(self):
		new_end = now_datetime()
		old_start = get_datetime(self.starts_on)
		old_end = get_datetime(self.ends_on)
		assert old_start and old_end  # for typechecking

		if old_start <= new_end <= old_end:
			self.ends_on = new_end
			return
		else:
			frappe.throw(
				_("Date must be between {0} and {1}").format(
					self.get_formatted("starts_on"),
					self.get_formatted("ends_on"),
				)
			)

	def has_website_permission(self, ptype, user, verbose=False):
		if ptype == "read":
			# Read-only, user has to use the website to cancel the bookings.
			return has_booking_permission(self, ptype=ptype, user=user, raise_exception=False)
		return False


def get_list_context(context=None):
	allow_event_cancellation = frappe.db.get_single_value("Booking Settings", "allow_event_cancellation")

	cancellation_delay = (
		cint(frappe.db.get_single_value("Booking Settings", "cancellation_delay")) / 60  # type: ignore
		if allow_event_cancellation
		else 0
	)
	context.update(
		{
			"show_sidebar": True,
			"show_search": True,
			"no_breadcrumbs": True,
			"title": _("Bookings"),
			"get_list": get_bookings_list,
			"row_template": "templates/includes/resource_booking/resource_booking_row.html",
			"can_cancel": allow_event_cancellation,
			"cancellation_delay": cancellation_delay,
			"header_action": frappe.render_template(
				"templates/includes/resource_booking/resource_booking_list_action.html",
				{"can_cancel": allow_event_cancellation, "cancellation_delay": cancellation_delay},
			),
			"list_footer": frappe.render_template(
				"templates/includes/resource_booking/resource_booking_list_footer.html", {}
			),
		}
	)


def get_bookings_list(doctype, txt, filters, limit_start, limit_page_length=20, order_by=None):
	from frappe.www.list import get_list

	user = frappe.session.user

	if user == "Guest":
		return []

	customers = set()
	or_filters = []

	contact: str | None = frappe.db.get_value("Contact", {"user": user}, "name")  # type: ignore
	if contact:
		contact_doc: Contact = frappe.get_doc("Contact", contact)  # type: ignore
		if customer := contact_doc.get_link_for("Customer"):
			customers.add(customer)

	all_customers, _ = get_customers_suppliers("Customer", user)
	customers.update(all_customers or [])

	or_filters.append(["user", "=", user])
	if customers:
		or_filters.append(["party_name", "in", customers])

	return get_list(
		doctype,
		txt,
		filters,
		limit_start,
		limit_page_length,
		ignore_permissions=True,
		or_filters=or_filters,
		order_by="starts_on desc",
	)


@frappe.whitelist(allow_guest=True)
def get_bookings_list_for_map(start, end):
	bookings_list = _get_events(getdate(start), getdate(end), resource=None, user=frappe.session.user)

	def get_title(x):
		return x.get("title", x.get("booking_resource", x.name))

	def is_all_day(x):
		return x.get("all_day", x.get("allDay", False))

	def get_color(x):
		if x.ends_on < frappe.utils.now_datetime():
			return "darkgrey"
		if x.status == "Cancelled":
			return "#ff4d4d"
		elif x.status == "Confirmed":
			return "#6195ff"
		elif x.status == "In cart":
			return "#b67890"
		return "#ff7846"

	return [
		dict(
			start=x.starts_on,
			end=x.ends_on,
			title=get_title(x),
			status=x.status,
			id=x.name,
			allDay=is_all_day(x),
			item_name=x.get("booking_resource"),
			backgroundColor=get_color(x),
			borderColor="darkgrey",
		)
		for x in bookings_list
	]


@frappe.whitelist()
def update_linked_transaction(transaction_type, line_item, resource_booking):
	has_booking_permission(resource_booking, raise_exception=True)
	return frappe.db.set_value(f"{transaction_type} Item", line_item, "resource_booking", resource_booking)


@frappe.whitelist()
def get_transactions_items(transaction_type, transactions):
	frappe.has_permission(transaction_type, "read", throw=True)
	transactions = frappe.parse_json(transactions)
	output = []
	for transaction in transactions:
		doc = frappe.get_doc(transaction_type, transaction)
		output.extend(doc.items)

	return output


def has_booking_permission(doc: ResourceBooking | str, ptype="write", user="", raise_exception=False):
	from frappe.permissions import has_permission

	if raise_exception:
		if not has_booking_permission(doc, ptype, user, raise_exception=False):
			frappe.throw("Not allowed", frappe.PermissionError)

	user = user or frappe.session.user
	if isinstance(doc, str):
		doc: ResourceBooking = frappe.get_doc("Resource Booking", doc)  # type: ignore

	if has_permission(doc.doctype, ptype, doc=doc, print_logs=False, user=user):
		return True

	if doc.user == user:
		return True

	customers, _ = get_customers_suppliers("Customer", user)
	if customers:
		for c in customers:
			if doc.party_name == c:
				return True

	return False


def has_cancel_permission(doc: ResourceBooking) -> bool:
	"""Check if the current session user can cancel this booking.

	- Staff with DocType-level write permission: allowed
	- Booking creator: allowed
	- Org member with p_cancel_org_bookings portal permission: allowed
	"""
	from frappe.permissions import has_permission as has_doctype_permission

	from bookings.ui.api_handlers.members import bookings_has_org_permission

	user = frappe.session.user

	if has_doctype_permission(doc.doctype, "write", doc=doc, print_logs=False, user=user):
		return True

	if doc.user == user:
		return True

	customers, _ = get_customers_suppliers("Customer", user)
	if customers and doc.party_name in customers:
		return bookings_has_org_permission("p_cancel_org_bookings")

	return False


@frappe.whitelist()
def cancel_appointment(id, force=False, render_row=False):
	booking: ResourceBooking = frappe.get_doc("Resource Booking", id)  # type: ignore
	if not has_cancel_permission(booking):
		frappe.throw("Not allowed", frappe.PermissionError)
	booking.flags.ignore_permissions = True
	booking.cancel_appointment(ignore_links=force)
	booking.save()
	if render_row:
		return do_render_row(booking)


@frappe.whitelist()
def end_booking_now(id, render_row=False):
	booking: ResourceBooking = frappe.get_doc("Resource Booking", id)  # type: ignore
	has_booking_permission(booking, raise_exception=True)
	booking.flags.ignore_permissions = True
	booking.end_now()
	booking.save()
	if render_row:
		return do_render_row(booking)


def do_render_row(doc: ResourceBooking):
	ctx = {"doc": doc}
	get_list_context(ctx)
	return frappe.render_template(ctx["row_template"], ctx)


@frappe.whitelist(allow_guest=True)
def get_item_uoms(item_code):
	return {
		"uoms": frappe.get_all(
			"UOM Conversion Detail",
			filters={"parent": item_code},
			fields=["distinct uom"],
			order_by="idx desc",
			as_list=1,
		),
		"sales_uom": frappe.get_cached_value("Item", item_code, "sales_uom"),
	}


@frappe.whitelist()
@deprecated
def book_new_slot(**kwargs):
	frappe.log_error(
		"book_new_slot is deprecated: use webshop.webshop.shopping_cart.booking.book_new_slot instead"
	)
	try:
		doc = frappe.get_doc(
			{
				"doctype": "Resource Booking",
				"item": kwargs.get("item"),
				"starts_on": kwargs.get("start"),
				"ends_on": kwargs.get("end"),
				"user": kwargs.get("user"),
				"status": kwargs.get("status") or "In cart",
				"event": kwargs.get("event"),
				"all_day": kwargs.get("all_day") or 0,
				"uom": kwargs.get("uom"),
				"sync_with_google_calendar": kwargs.get("sync_with_google_calendar")
				or frappe.db.get_single_value("Booking Settings", "sync_with_google_calendar"),
				"deduct_booking_credits": sbool(kwargs.get("with_credits")),
			}
		).insert(ignore_permissions=True)

		return doc
	except Exception:
		if frappe.db.get_value("User", frappe.session.user, "user_type") != "System User":
			frappe.log_error(_("New resource booking error"))


@frappe.whitelist()
def book_new_slot_from_event(**kwargs):
	frappe.only_for("Desk User")
	doc = frappe.new_doc("Resource Booking")
	doc.update(
		{
			"booking_resource": kwargs.get("booking_resource"),
			"starts_on": kwargs.get("start"),
			"ends_on": kwargs.get("end"),
			"user": kwargs.get("user"),
			"status": kwargs.get("status") or "In cart",
			"event": kwargs.get("event"),
			"all_day": kwargs.get("all_day") or 0,
			"uom": kwargs.get("uom"),
			"sync_with_google_calendar": kwargs.get("sync_with_google_calendar")
			or frappe.db.get_single_value("Booking Settings", "sync_with_google_calendar"),
			"deduct_booking_credits": sbool(kwargs.get("with_credits")),
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


@frappe.whitelist()
def remove_booked_slot(name):
	has_booking_permission(name, raise_exception=True)
	try:
		for dt in ["Quotation", "Sales Order"]:
			linked_docs = frappe.get_all(
				f"{dt} Item", filters={"resource_booking": name, "parenttype": dt}, fields=["name", "parent"]
			)
			for d in linked_docs:
				doc = frappe.get_doc(dt, d.get("parent"))
				if len(doc.items) > 1:
					doc.items = [i for i in doc.items if i.resource_booking != name]
					doc.flags.ignore_permissions = True
					doc.save()
				else:
					frappe.delete_doc(dt, doc.name, ignore_permissions=True, force=True)

		return frappe.delete_doc("Resource Booking", name, ignore_permissions=True, force=True)
	except frappe.TimestampMismatchError:
		frappe.get_doc("Resource Booking", name).reload()
		remove_booked_slot(name)


# TODO: refactor with a class and add an option to get monthly availabilities
@frappe.whitelist(allow_guest=True)
def get_availabilities(resource: str, start, end, uom: str | None = None, user: str | None = None, limit=0):
	return ResourceBookingAvailabilities(
		resource=resource, start=start, end=end, uom=uom, user=user, limit=limit
	).get_available_slots()


def _parse_date_or_datetime(s: str):
	from frappe.utils.data import convert_utc_to_system_timezone

	if isinstance(s, str):
		if s.endswith("Z"):
			d = get_datetime(s.rstrip("Z"))
			d = convert_utc_to_system_timezone(d)
			return d.replace(tzinfo=None)

		if len(s) <= 10:
			return datetime.datetime.strptime(s, "%Y-%m-%d")

	return get_datetime(s)


class ResourceBookingAvailabilities:
	def __init__(
		self,
		*,
		resource: str,
		start: str | datetime.datetime | None,
		end: str | datetime.datetime | None,
		uom: str | None = None,
		user: str | None = None,
		limit: int = 0,  # does NOT work well with exceptions
		**kwargs,
	):
		self.resource = resource
		self.start = start
		self.end = end
		self.limit = int(limit)
		self.init = _parse_date_or_datetime(self.start)
		self.finish = _parse_date_or_datetime(self.end)
		self.user = user or frappe.session.user

		if user == "*" and not frappe.has_permission("Resource Booking", "read"):
			user = frappe.session.user

		self.resource_doc: BookingResource = frappe.get_cached_doc("Booking Resource", self.resource)  # type: ignore

		self.uom = uom or self.resource_doc.sales_uom
		self.duration = get_uom_in_minutes(self.uom)

		if self.duration == 0:
			if not self.uom:
				frappe.throw(_("UOM is not set for resource {0}").format(self.resource))
			frappe.throw(_("UOM {0} is not supported").format(self.uom))

	def get_available_slots(self):
		if not self.duration:
			return []
		if not self.init or not self.finish:
			return []

		effective_finish = self.finish
		if self._max_allowed_start and self._max_allowed_start < effective_finish:
			effective_finish = self._max_allowed_start

		output = []

		seen: set[str] = set()
		for dt in daterange_including_start(self.init, effective_finish):
			# For each day, get the available slots
			for slot in self._check_availability(dt):
				slot_id = slot.get("id")
				if (not slot_id) or (slot_id not in seen):
					# Deduplicate events that span multiple days
					seen.add(slot_id)
					output.append(slot)
				if self.limit and len(output) >= self.limit:
					break
			if self.limit and len(output) >= self.limit:
				break

		# filter out exclusions
		if cal_name := self.item_calendar.get("name"):
			eng = AvailabilityExceptionEngine(cal_name)

			for op in eng.get_operations():
				if op.dt_start > effective_finish or op.dt_end < self.init:
					continue
				if op.type == "+":
					sch: prepared_schedule_line_t = {
						"start": op.dt_start,
						"base_start": op.dt_start,
						"end": op.dt_end,
						"whole": False,
					}
					slots = self._get_availability_from_schedule([sch])
					slots = eng.filter_keep_in_range(self.init, effective_finish, slots)
					output.extend(slots)
				elif op.type == "-":
					output = eng.filter_from_op(op, output)

		# Also filter slots added by `+` exception operations, which bypass the
		# day iteration and its _min_allowed_start-shifted dt_now.
		if self.minimum_notice_in_seconds or self._max_allowed_start:
			output = [
				s for s in output
				if self._min_allowed_start <= get_datetime(s.get("start")) <= (self._max_allowed_start or get_datetime(s.get("start")))
			]

		if self.limit:
			output = output[: self.limit]
		return output

	@cached_property
	def item_calendar(self):
		return get_availability(self.resource, self.uom)

	@cached_property
	def minimum_duration_in_seconds(self):
		return frappe.cint(self.item_calendar.get("minimum_duration_in_seconds") or 1)

	@cached_property
	def minimum_notice_in_seconds(self) -> int:
		return cint(self.item_calendar.get("minimum_notice_in_seconds"))

	@cached_property
	def maximum_notice_in_seconds(self) -> int:
		return cint(self.item_calendar.get("maximum_notice_in_seconds"))

	@cached_property
	def _min_allowed_start(self) -> datetime.datetime:
		return now_datetime() + timedelta(seconds=self.minimum_notice_in_seconds)

	@cached_property
	def _max_allowed_start(self) -> datetime.datetime | None:
		if not self.maximum_notice_in_seconds:
			return None
		return now_datetime() + timedelta(seconds=self.maximum_notice_in_seconds)

	def _check_availability(self, date):
		date = getdate(date)
		if not date:
			return []

		schedules = self.generate_schedules_for_date(date)
		yield from self._get_availability_from_schedule(schedules)

	def generate_schedules_for_date(self, date: datetime.date):
		day = calendar.day_name[date.weekday()]

		# Shift "now" by the minimum notice so earlier slots are skipped like past ones.
		dt_now = self._min_allowed_start
		if cal := self.item_calendar["calendar"]:
			schedule_for_the_day = filter(lambda x: x.get("day") == day, cal)
			for line in schedule_for_the_day:
				line_start, line_end = self.get_schedule_line_as_datetime_tuple(date, line)

				if dt_now >= line_end:
					continue  # The line already ended, no slot can be booked

				start = line_start
				if dt_now > line_start:
					# The line already started, some slots need to be skipped
					new_start = self._round_datetime_in_slot(dt_now, line_start)
					if new_start < line_end:
						start = new_start
					else:
						start = line_end

				whole = line.get("whole", None)
				sch: "prepared_schedule_line_t" = {
					"start": start,
					"end": line_end,
					"whole": whole,
					"base_start": line_start,
				}
				yield sch

	def get_schedule_line_as_datetime_tuple(self, date: datetime.date, line):
		day_start = datetime.datetime.combine(date, get_time(line.start_time))
		if line.end_time <= line.start_time:
			# When the end time is before the start time, it means that the schedule ends the next day.
			date = add_days(date, 1)  # type: ignore
		day_end = datetime.datetime.combine(date, get_time(line.end_time))
		return (day_start, day_end)

	def _round_datetime_in_slot(
		self,
		dt: datetime.datetime,
		slot_start: datetime.datetime,
		interval_in_minutes: int | None = None,
	):
		from math import ceil, floor

		assert (
			dt >= slot_start
		), "_round_datetime_in_slot: Datetime to round should be after the beginning of the slot."
		interval_in_minutes = interval_in_minutes or int(
			datetime.timedelta(minutes=cint(self.duration)).total_seconds() / 60
		)
		if not interval_in_minutes:
			return dt

		offset = dt - slot_start  # How far into the slot is the current time?
		offset_in_minutes = offset.total_seconds() / 60

		if self.minimum_duration_in_seconds:
			rounded_offset_in_minutes = interval_in_minutes * floor(offset_in_minutes / interval_in_minutes)
			new_dt = slot_start + datetime.timedelta(minutes=rounded_offset_in_minutes)
			if (dt - new_dt).total_seconds() > self.minimum_duration_in_seconds:
				return new_dt  # There is enough time in this slot

		# Round the offset to the nearest interval
		rounded_offset_in_minutes = interval_in_minutes * ceil(offset_in_minutes / interval_in_minutes)
		new_dt = slot_start + datetime.timedelta(minutes=rounded_offset_in_minutes)
		return new_dt

	def _get_availability_from_schedule(self, schedules: "Iterable[prepared_schedule_line_t]"):
		for line in schedules:
			# We try to get all the events between line.base_start (start of day) and line.end (end of day).
			# The base_start is the specified start date in the booking calendar, regardless of the current time.
			booked_items = _get_events(line.get("base_start"), line.get("end"), resource=self.resource_doc)
			scheduled_items = []
			for event in booked_items:
				e_start = get_datetime(event.get("starts_on"))
				e_end = get_datetime(event.get("ends_on"))
				# Only keep booked events that overlap the schedule slot
				if e_start and e_end and (e_start < line.get("end")) and (e_end > line.get("base_start")):
					scheduled_items.append(event)

			yield from self._find_available_slot(line, scheduled_items)

	def _has_whole_slot_overlap(
		self,
		line_start: datetime.datetime,
		line_end: datetime.datetime,
		current_schedule: list[tuple[datetime.datetime, datetime.datetime]],
	):
		simultaneous_bookings_allowed = self.resource_doc.get("simultaneous_bookings_allowed") or 1
		n_overlaps = 1  # Offset by 1 because we take into account the future slot that can be booked
		for start, end in current_schedule:
			if line_start <= end and start <= line_end:
				# For each overlapping item
				n_overlaps += 1
				if n_overlaps >= simultaneous_bookings_allowed:
					return True
		return False

	@cached_property
	def simultaneous_booking_allowed(self):
		return frappe.db.get_single_value("Booking Settings", "enable_simultaneous_booking")

	def _find_available_slot(self, line: "prepared_schedule_line_t", scheduled_items):
		slots = []
		output = []

		if self.user == "*":
			user_scheduled_items = scheduled_items
		else:
			user_scheduled_items = (x for x in scheduled_items if x.get("user") == self.user)

		simultaneous_booking_allowed = self.simultaneous_booking_allowed  # TODO: Remove global setting
		if simultaneous_booking_allowed:
			scheduled_items = self.check_simultaneaous_bookings(scheduled_items)

		slots.extend(
			self._get_all_slots(
				line,
				simultaneous_booking_allowed,
				scheduled_items,
			)
		)

		if not slots and not scheduled_items:
			slots.extend(self._get_all_slots(line, simultaneous_booking_allowed))

		for slot in slots:
			out = self.get_available_dict(slot)
			try:
				count = get_booking_count(self.resource, out.get("start"), out.get("end"))
				out.remaining = count.get("remaining")
			except Exception:
				pass
			output.append(out)

		for scheduled_item in user_scheduled_items:
			added = False

			if scheduled_item.get("status") == "In cart":
				status = "selected"
			elif scheduled_item.get("status") == "Confirmed":
				status = "confirmed"
			else:
				status = "blocked"

			for out in output:
				if (
					out.get("start") == scheduled_item.get("starts_on").isoformat()
					and out.get("end") == scheduled_item.get("ends_on").isoformat()
				):
					out.id = scheduled_item.get("name")
					out.status = status
					out.number += 1
					added = True

				# if getdate(out.get("start")) == getdate(scheduled_item.get("starts_on")) or getdate(out.get("end")) == getdate(scheduled_item.get("ends_on")):
				# 	out.color = "red"

			if not added:
				out = self.get_available_dict(scheduled_item, status)
				out.allDay = scheduled_item.get("all_day")
				# out.color = "green"
				out.number += 1
				output.append(out)

		return output

	def check_simultaneaous_bookings(self, scheduled_items):
		import itertools
		from operator import itemgetter

		simultaneous_bookings = self.resource_doc.get("simultaneous_bookings_allowed") or 1
		sorted_schedule = sorted(scheduled_items, key=itemgetter("starts_on"))  # always sort
		for _key, group in itertools.groupby(sorted_schedule, key=lambda x: x["starts_on"]):
			grouped_sch = [x.get("name") for x in list(group)]
			if len(grouped_sch) == simultaneous_bookings:
				scheduled_items = [x for x in scheduled_items if x.get("name") not in grouped_sch[:-1]]
			elif len(grouped_sch) < simultaneous_bookings:
				scheduled_items = [x for x in scheduled_items if x.get("name") not in grouped_sch]

		return scheduled_items

	def _get_all_slots(
		self, line: "prepared_schedule_line_t", simultaneous_booking_allowed, scheduled_items=None
	):
		line_start = line.get("start")
		line_end = line.get("end")

		assert isinstance(line_start, datetime.datetime)
		assert isinstance(line_end, datetime.datetime)

		# Compute existing items
		if not scheduled_items:
			scheduled_items = []

		current_schedule = []
		for scheduled_item in scheduled_items:
			sch_start = get_datetime(scheduled_item.get("starts_on"))
			sch_end = get_datetime(scheduled_item.get("ends_on"))
			if not sch_start or not sch_end:
				continue  # For some reason this fails
			if sch_start < line_start:
				# Ok, but the scheduled item begins before the current slot, trim it.
				current_schedule.append((line_start, sch_end))
			elif sch_start < line_end:
				# Ok, the scheduled item ends before the end of the slot, keep it.
				current_schedule.append((sch_start, sch_end))

		if line.get("whole"):
			# Too small to fit a slot
			if (line_end - line_start).total_seconds() < self.minimum_duration_in_seconds:
				return []

			if self._has_whole_slot_overlap(line_start, line_end, current_schedule):
				return []

			return [{"starts_on": line_start, "ends_on": line_end}]

		interval = datetime.timedelta(minutes=cint(self.duration))

		slots = sorted([(line_start, line_start), (line_end, line_end)])

		if simultaneous_booking_allowed:
			vanilla_start_times = []
			for start, end in ((slots[i][0], slots[i + 1][0]) for i in range(len(slots) - 1)):
				while start + interval <= end:
					vanilla_start_times.append(start)
					start += interval

		if current_schedule:
			sorted_schedule = list(reduced(sorted(current_schedule, key=lambda x: x[0])))
			slots = sorted([(line_start, line_start), *sorted_schedule, (line_end, line_end)])

		free_slots = []
		for start, end in ((slots[i][1], slots[i + 1][0]) for i in range(len(slots) - 1)):
			while start + interval <= end:
				if simultaneous_booking_allowed:
					if start not in vanilla_start_times:
						vanilla_start = [x for x in vanilla_start_times if start + interval <= x]
						if vanilla_start:
							start = vanilla_start[0]
				free_slots.append({"starts_on": start, "ends_on": start + interval})
				start += interval

		return free_slots

	def get_available_dict(self, slot, status=None):
		"""
		Status can be:
		        - available
		        - selected
		"""
		return frappe._dict(
			{
				"start": slot.get("starts_on").isoformat(),
				"end": slot.get("ends_on").isoformat(),
				"id": slot.get("name") or frappe.generate_hash(length=8),
				"status": status or "available",
				"number": 0,
				"total_available": self.resource_doc.get("simultaneous_bookings_allowed"),
				# "display": "background",
				# "color": None,
				# "allDay": 1,
			}
		)


@frappe.whitelist()
def get_resource_ids_for_planning(doctype: str, resource: str, filters=None):
	"""Return resource rows for the planning view.

	When the selected resource field is ``booking_resource``, all Booking
	Resource records are returned so that the timeline is never empty.
	For any other resource field the standard frappe helper is used.
	"""
	if resource == "booking_resource":
		title_field = frappe.get_meta("Booking Resource").get_title_field()
		R = frappe.qb.DocType("Booking Resource")
		return (
			frappe.qb.from_(R)
			.where(R.disabled == 0)
			.select(R.name.as_("id"), R[title_field].as_("title"))
			.run(as_dict=True)
		)

	from frappe.desk.calendar import get_resource_ids

	return get_resource_ids(doctype=doctype, resource=resource, filters=filters)


@frappe.whitelist()
def get_events_for_calendar(doctype, start, end, field_map, filters=None, fields=None):
	assert doctype in (
		None,
		"",
		"Resource Booking",
	), "get_events_for_calendar: expected the doctype to be Resource Booking"
	# Note: we ignore the doctype because we return Resource Booking and Subscription objects
	if isinstance(field_map, str):
		field_map: dict = frappe.parse_json(field_map)

	if fields and isinstance(fields, str):
		fields: list = frappe.parse_json(fields)

	fields = fields or []  # default value

	for f in field_map.values():
		dt = doctype
		doc_meta = frappe.get_meta(dt)
		if doc_meta.has_field(f):
			fields.append(f)

	if filters and isinstance(filters, str):
		filters: dict | list = frappe.parse_json(filters)
		if isinstance(filters, list):
			# Normalize the filters to [table, field, operator, value]
			for i, f in enumerate(filters):
				if len(f) >= 4:
					f = [f[0], f[1], f[2], f[3]]
				elif len(f) == 3:
					f = [doctype, f[0], f[1], f[2]]
				filters[i] = f

	events: list = _get_events(start, end, resource=None, user=None, filters=filters, fields=fields)
	return events


def _get_events(
	start, end, resource=None, user=None, filters: list | dict | None = None, fields: list | None = None
):
	from pypika import Criterion
	from pypika import functions as fn

	if user == "Guest":
		return []

	assert (not fields) or isinstance(
		fields, (list | tuple | set)
	), "`fields` parameters must be a list, tuple, set, or None"
	filters = filters or []

	IB = frappe.qb.DocType("Resource Booking")
	all_fields = list(
		{
			"starts_on",
			"ends_on",
			"all_day",
			IB.booking_resource.as_("resource_name"),
			"name",
			"repeat_this_event",
			"rrule",
			"user",
			"status",
			*(fields or []),
		}
	)

	time_condition_1 = (IB.starts_on < end) & (IB.ends_on > start)
	time_condition_2 = (
		(IB.starts_on < end)
		& (IB.repeat_this_event == 1)
		& (fn.Coalesce(IB.repeat_till, "3000-01-01") > start)
	)

	extra_conditions = []
	if resource:
		resource_name = resource if isinstance(resource, str) else resource.name
		extra_conditions.append(IB.booking_resource == resource_name)
	if user:
		customers, _ = get_customers_suppliers("Customer", user)
		cond = IB.user == user
		if customers:
			cond |= IB.party_name.isin(customers)
		extra_conditions.append(cond)

	# Build status exclusion list based on setting
	excluded_statuses = ["Cancelled"]
	if not frappe.db.get_single_value("Booking Settings", "not_confirmed_bookings_block_slot"):
		excluded_statuses.append("Not confirmed")

	query = (
		frappe.qb.get_query("Resource Booking", filters=filters)
		.select(*all_fields)
		.where(IB.status.notin(excluded_statuses))
		.where(time_condition_1 | time_condition_2)
		.where(Criterion.all(extra_conditions))
	)
	events = query.run(as_dict=1)

	# Note: do not forward the fields/filters arguments to _get_subscriptions_as_events
	subscriptions_as_events = _get_subscriptions_as_events(
		start, end, resource=resource, user=user, fields=None, filters=None
	)
	events += subscriptions_as_events

	result = []

	for event in events:
		if event.get("repeat_this_event") == 1:
			result.extend(process_recurring_events(event, start, end, "starts_on", "ends_on", "rrule"))
		else:
			result.append(event)

	return result


def _get_subscriptions_as_events(start, end, resource=None, user=None, fields=None, filters=None):
	subscriptions = _get_booking_subscriptions_between(
		start, end, resource=resource, user=user, fields=fields, filters=filters
	)
	display_subscriptions = bool(
		frappe.db.get_single_value("Booking Settings", "display_subscriptions_in_calendar")
	)

	events = []
	for sub in subscriptions:
		qty = sub["qty"]
		booked_item = sub["booked_item"]
		customer = sub["customer"]

		title = booked_item
		if qty > 1:
			title = f"{qty} × {title}"
		if customer:
			title += " - " + customer

		title = frappe._("{0}: {1}").format(
			frappe._("Subscription"),
			title,
		)

		events.append(
			frappe._dict(
				{
					**sub,
					"starts_on": get_datetime(sub["start"]),
					"ends_on": get_datetime(sub["end"]),
					"item_name": booked_item,
					"title": title,
					"name": sub["name"],
					"doctype": "Subscription",
					# "repeat_this_event": 1,
					# "rrule": "RRULE:FREQ=HOURLY",
					# "user": sub["_customers"][0] if sub["_customers"] and len(sub["_customers"]) > 0,
					"status": "Confirmed",
					"all_day": 1,
					"startEditable": False,
					"durationEditable": False,
					"display": "auto" if display_subscriptions else "none",
				}
			)
		)
	return events


def _get_booking_subscriptions_between(
	after_date,
	before_date,
	resource: str | None = None,
	user: str | None = None,
	fields: list | None = None,
	filters: list | dict | None = None,
):
	from pypika import Criterion, Field
	from pypika import functions as fn

	Subscription = frappe.qb.DocType("Subscription")
	SubscriptionPlanDetail = frappe.qb.DocType("Subscription Plan Detail")

	doc_meta = frappe.get_meta("Subscription")
	all_fields = []
	if fields:
		fields.extend(fieldname for fieldname in fields if doc_meta.has_field(fieldname))
	for d in doc_meta.fields:
		if d.fieldtype == "Color":
			all_fields.append(Subscription.field(d.fieldname).as_("color"))
			break

	start_field = fn.Coalesce(SubscriptionPlanDetail.from_date, Subscription.start, "0000-00-00")
	end_field = fn.Coalesce(SubscriptionPlanDetail.to_date, Subscription.cancellation_date, "9999-01-01")

	item_field: Field = SubscriptionPlanDetail.booked_item
	booking_resource_field: Field = SubscriptionPlanDetail.booking_resource

	all_filters = [
		start_field < before_date,
		end_field > after_date,
	]
	if resource:
		resource_name = resource if isinstance(resource, str) else resource.name
		all_filters.append(booking_resource_field == resource_name)  # Must book this exact item
	else:
		all_filters.append(booking_resource_field.isnotnull())  # Must be a booking subscription

	if user:
		customers, _ = get_customers_suppliers("Customer", user)
		if customers:
			all_filters.append(Subscription.customer.isin(customers))
		else:
			return []

	all_fields.extend(
		(
			Subscription.name.as_("name"),
			SubscriptionPlanDetail.name.as_("plan_detail_name"),
			SubscriptionPlanDetail.qty,
			start_field.as_("start"),
			end_field.as_("end"),
			item_field.as_("booked_item"),
			booking_resource_field.as_("booking_resource"),
			Subscription.customer.as_("customer"),
		)
	)

	query = (
		frappe.qb.get_query("Subscription", filters=(filters or []))
		.select(*all_fields)
		.join(SubscriptionPlanDetail)
		.on(
			(Subscription.name == SubscriptionPlanDetail.parent)
			& (SubscriptionPlanDetail.parenttype == "Subscription")
		)  # NOTE: Plans are present in both Subscription and Subscription template
		.where(Criterion.all(all_filters))
	)

	subscriptions = query.run(as_dict=True)

	# Update subscriptions to strip the time component in the datetime
	for s in subscriptions:
		if not s.booked_item:
			continue

		if abs(round(s["qty"]) - s["qty"]) > 1e-6:
			raise ValueError("Non integer quantity of booked slots.")
		s["start"] = getdate(s["start"])
		s["end"] = getdate(s["end"])
		s["qty"] = int(s["qty"])
		s["color"] = s.get("color", "#77bbff")

	return subscriptions


def get_availability(resource: str | None = None, uom: str | None = None) -> "availability_t":
	# Override the calendar with a custom one
	for hook in frappe.get_hooks("get_availability"):
		calendar = frappe.call(hook, resource=resource, uom=uom)
		if not calendar:
			continue
		if isinstance(calendar, str):
			calendar = frappe.get_doc("Booking Availability", calendar)
		if calendar:
			lines = calendar.get("slots")
			lines = list(map(lambda x: x.as_dict(), lines))
			return {
				"type": str(calendar.get("type")),
				"calendar": lines,  # type: ignore
				"name": str(calendar.name),
				"minimum_duration_in_seconds": calendar.get("minimum_duration_in_seconds"),
				"minimum_notice_in_seconds": cint(calendar.get("minimum_notice")),
				"maximum_notice_in_seconds": cint(calendar.get("maximum_notice")),
			}

	return {
		"type": "Daily",
		"calendar": [],
		"name": None,
		"minimum_notice_in_seconds": 0,
		"maximum_notice_in_seconds": 0,
	}  # type: ignore


def get_uom_in_minutes(uom=None, minute_uom=None):
	minute_uom = minute_uom or frappe.db.get_single_value("Booking Settings", "minute_uom")
	if uom == minute_uom:
		return 1

	return frappe.db.get_value("UOM Conversion Factor", dict(from_uom=uom, to_uom=minute_uom), "value") or 0


def get_sales_qty(item, start, end):
	minute_uom = frappe.db.get_single_value("Booking Settings", "minute_uom")
	sales_uom = frappe.get_cached_value("Item", item, "sales_uom") or frappe.get_cached_value(
		"Item", item, "stock_uom"
	)
	duration = time_diff_in_minutes(end, start)

	if sales_uom == minute_uom:
		return duration

	conversion_factor = (
		frappe.db.get_value("UOM Conversion Factor", dict(from_uom=sales_uom, to_uom=minute_uom), "value")
		or 1
	)

	return flt(duration) / flt(conversion_factor)  # type: ignore


def daterange(start_date, end_date):
	if start_date < get_datetime(now()):
		start_date = datetime.datetime.now().replace(
			hour=0, minute=0, second=0, microsecond=0
		) + datetime.timedelta(days=1)
	for n in range(int((end_date - start_date).days)):
		yield start_date + timedelta(n)


def daterange_including_start(start_date, end_date):
	if start_date < get_datetime(now()):
		start_date = datetime.datetime.now()
	start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
	for n in range(int((end_date - start_date).days)):
		yield start_date + timedelta(n)


def reduced(timeseries):
	prev = datetime.datetime.min
	for start, end in timeseries:
		if end > prev:
			prev = end
			yield start, end


def delete_linked_resource_bookings(doc, method):
	for item in doc.items:
		if item.resource_booking:
			frappe.delete_doc("Resource Booking", item.resource_booking, ignore_permissions=True, force=True)


def clear_draft_bookings():
	drafts = frappe.get_all("Resource Booking", filters={"status": "In cart"}, fields=["name", "modified"])
	if not drafts:
		return

	clearing_duration = (
		frappe.db.get_value("Booking Settings", None, "clear_item_booking_draft_duration") or 0
	)

	if cint(clearing_duration) <= 0:  # type: ignore
		return

	for draft in drafts:
		if now_datetime() > draft.get("modified") + datetime.timedelta(minutes=cint(clearing_duration)):
			remove_booked_slot(draft.get("name"))


@frappe.whitelist()
def make_quotation(source_name: str, target_doc: str | None = None):
	def set_missing_values(source, target):
		quotation: "Quotation" = frappe.get_doc(target)  # type: ignore
		quotation.order_type = "Maintenance"
		company_currency = frappe.get_cached_value("Company", quotation.company, "default_currency")

		if quotation.quotation_to == "Customer" and quotation.party_name:
			party_account_currency = get_party_account_currency(
				"Customer", quotation.party_name, quotation.company
			)
		else:
			party_account_currency = company_currency

		quotation.currency = party_account_currency or company_currency

		if company_currency == quotation.currency:
			exchange_rate = 1
		else:
			exchange_rate = get_exchange_rate(
				quotation.currency, company_currency, quotation.transaction_date, args="for_selling"
			)

		quotation.conversion_rate = exchange_rate

		# add item
		quotation.append(
			"items",
			{
				"item_code": source.item,
				"qty": get_sales_qty(source.item, source.starts_on, source.ends_on),
				"uom": frappe.get_cached_value("Item", source.item, "sales_uom"),
				"resource_booking": source.name,
			},
		)

		quotation.run_method("set_missing_values")
		quotation.run_method("set_other_charges")
		quotation.run_method("calculate_taxes_and_totals")

	doclist = get_mapped_doc(
		"Resource Booking",
		source_name,
		{
			"Resource Booking": {
				"doctype": "Quotation",
				"field_map": {"party_type": "quotation_to"},
				"field_no_map": ["status", "naming_series"],
			}
		},
		target_doc,
		set_missing_values,
	)

	return doclist


@frappe.whitelist()
def make_sales_order(source_name: str, target_doc: str | None = None):
	def set_missing_values(source, target):
		from erpnext.controllers.accounts_controller import get_default_taxes_and_charges

		sales_order: SalesOrder = frappe.get_doc(target)
		sales_order.order_type = "Maintenance"
		company_currency = frappe.get_cached_value("Company", sales_order.company, "default_currency")

		party_account_currency = get_party_account_currency(
			"Customer", sales_order.customer, sales_order.company
		)

		sales_order.currency = party_account_currency or company_currency

		if company_currency == sales_order.currency:
			exchange_rate = 1
		else:
			exchange_rate = get_exchange_rate(
				sales_order.currency, company_currency, sales_order.transaction_date, args="for_selling"
			)

		sales_order.conversion_rate = exchange_rate

		# add item
		sales_order.append(
			"items",
			{
				"item_code": source.item,
				"qty": get_sales_qty(source.item, source.starts_on, source.ends_on),
				"uom": frappe.get_cached_value("Item", source.item, "sales_uom"),
				"resource_booking": source.name,
			},
		)

		# get default taxes
		taxes = get_default_taxes_and_charges("Sales Taxes and Charges Template", company=sales_order.company)
		if taxes.get("taxes"):
			sales_order.update(taxes)

		sales_order.run_method("set_missing_values")
		sales_order.run_method("calculate_taxes_and_totals")

	doclist = get_mapped_doc(
		"Resource Booking",
		source_name,
		{
			"Resource Booking": {
				"doctype": "Sales Order",
				"field_map": {"party_name": "customer"},
				"field_no_map": ["status", "naming_series"],
			}
		},
		target_doc,
		set_missing_values,
	)

	return doclist


@frappe.whitelist()
def make_sales_invoice(source_name: str, target_doc: str | None = None):
	def set_missing_values(source, target):
		from erpnext.controllers.accounts_controller import get_default_taxes_and_charges

		sales_invoice: SalesInvoice = frappe.get_doc(target)
		company_currency = frappe.get_cached_value("Company", sales_invoice.company, "default_currency")

		party_account_currency = get_party_account_currency(
			"Customer", sales_invoice.customer, sales_invoice.company
		)

		sales_invoice.currency = party_account_currency or company_currency

		if company_currency == sales_invoice.currency:
			exchange_rate = 1
		else:
			exchange_rate = get_exchange_rate(
				sales_invoice.currency, company_currency, sales_invoice.posting_date, args="for_selling"
			)

		sales_invoice.conversion_rate = exchange_rate

		sales_invoice.append(
			"items",
			{
				"item_code": source.item,
				"qty": get_sales_qty(source.item, source.starts_on, source.ends_on),
				"uom": frappe.get_cached_value("Item", source.item, "sales_uom"),
				"resource_booking": source.name,
			},
		)

		taxes = get_default_taxes_and_charges(
			"Sales Taxes and Charges Template", company=sales_invoice.company
		)
		if taxes.get("taxes"):
			sales_invoice.update(taxes)

		sales_invoice.run_method("set_missing_values")
		sales_invoice.run_method("calculate_taxes_and_totals")

	doclist = get_mapped_doc(
		"Resource Booking",
		source_name,
		{
			"Resource Booking": {
				"doctype": "Sales Invoice",
				"field_map": {"party_name": "customer"},
				"field_no_map": ["status", "naming_series"],
			}
		},
		target_doc,
		set_missing_values,
	)

	return doclist


@frappe.whitelist()
def make_booking_credit_usage(source_name: str, target_doc: str | None = None):
	def set_missing_values(source, target):
		result = get_booking_credit_types_for_resource(source.booking_resource, source.uom)
		if result:
			target.booking_credit_type = result[0]

	doclist = get_mapped_doc(
		"Resource Booking",
		source_name,
		{"Resource Booking": {"doctype": "Booking Credit Usage", "field_map": {"party_name": "customer"}}},
		target_doc,
		set_missing_values,
	)

	return doclist


def register_google_calendar_resource(doc, method, *args, **kwargs):
	if method == "on_trash":
		frappe.db.set_value("Booking Resource", {"google_calendar": doc.name}, "google_calendar", "")
		return

	if doc.reference_document != "Resource Booking":
		return
	if not doc.booking_resource:
		return

	frappe.db.set_value("Booking Resource", doc.booking_resource, "google_calendar", doc.name)
	doc.booking_resource = ""  # The field is just there to make it easier to setup


def get_calendar_resource(account):
	return frappe.db.get_value(
		"Booking Resource", dict(google_calendar=account.name, disabled=0), ["name", "calendar_color"]
	)


def insert_event_to_calendar(account, event, recurrence=None):
	"""
	Inserts event in Dokos Calendar during Sync
	"""
	start = event.get("start")
	end = event.get("end")

	if resource_values := get_calendar_resource(account):
		booking_resource, color = resource_values
	else:
		frappe.throw(_("Booking Resource not found for Google Calendar {0}").format(repr(account.name)))

	calendar_event = {
		"doctype": "Resource Booking",
		"booking_resource": booking_resource,
		"color": color,
		"title": event.get("summary"),
		"notes": event.get("description"),
		"sync_with_google_calendar": 1,
		"google_calendar": account.name,
		"google_calendar_id": account.google_calendar_id,
		"google_calendar_event_id": event.get("id"),
		"rrule": recurrence,
		"starts_on": get_datetime(start.get("date"))
		if start.get("date")
		else get_timezone_naive_datetime(start),
		"ends_on": get_datetime(end.get("date")) if end.get("date") else get_timezone_naive_datetime(end),
		"all_day": 1 if start.get("date") else 0,
		"repeat_this_event": 1 if recurrence else 0,
		"status": "Confirmed",
	}
	doc = frappe.get_doc(calendar_event)
	doc.flags.pulled_from_google_calendar = True
	doc.insert(ignore_permissions=True)


def update_event_in_calendar(account, event, recurrence=None):
	"""
	Updates Event in Dokos Calendar if any existing Google Calendar Event is updated
	"""
	start = event.get("start")
	end = event.get("end")

	calendar_event = frappe.get_doc("Resource Booking", {"google_calendar_event_id": event.get("id")})

	if resource_values := get_calendar_resource(account):
		booking_resource, _ = resource_values
	else:
		frappe.throw(_("Booking Resource not found for Google Calendar {0}").format(repr(account.name)))

	updated_event = {
		"booking_resource": booking_resource,
		"title": event.get("summary"),
		"notes": event.get("description"),
		"rrule": recurrence,
		"starts_on": get_datetime(start.get("date"))
		if start.get("date")
		else get_timezone_naive_datetime(start),
		"ends_on": get_datetime(end.get("date")) if end.get("date") else get_timezone_naive_datetime(end),
		"all_day": 1 if start.get("date") else 0,
		"repeat_this_event": 1 if recurrence else 0,
		"status": "Confirmed",
	}

	update = False
	for field in updated_event:
		if field == "rrule" and recurrence:
			update = calendar_event.get(field) is None or (
				set(calendar_event.get(field).split(";")) != set(updated_event.get(field).split(";"))
			)
		else:
			update = str(calendar_event.get(field)) != str(updated_event.get(field))
		if update:
			break

	if update:
		calendar_event.update(updated_event)
		calendar_event.flags.pulled_from_google_calendar = True
		calendar_event.save()


def cancel_event_in_calendar(account, event):
	# If any synced Google Calendar Event is cancelled, then close the Event
	add_comment = False

	if booking_event := frappe.db.exists(
		"Resource Booking",
		{"google_calendar_id": account.google_calendar_id, "google_calendar_event_id": event.get("id")},
	):
		booking = frappe.get_doc("Resource Booking", booking_event)

		try:
			booking.flags.pulled_from_google_calendar = True
			booking.delete()
			add_comment = False
		except frappe.LinkExistsError:
			# Try to delete event, but only if it has no links
			add_comment = True

	if add_comment:
		frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Info",
				"reference_doctype": "Resource Booking",
				"reference_name": booking.get("name"),
				"content": " {}".format(_("- Event deleted from Google Calendar.")),
			}
		).insert(ignore_permissions=True)


def insert_event_in_google_calendar(doc, method=None):
	"""
	Insert Events in Google Calendar if sync_with_google_calendar is checked.
	"""
	if (
		not doc.sync_with_google_calendar
		or doc.flags.pulled_from_google_calendar
		or not frappe.db.exists(
			"Google Calendar", {"name": doc.google_calendar, "push_to_google_calendar": 1}
		)
	):
		return

	google_calendar, account = get_google_calendar_object(doc.google_calendar)

	event = {
		"summary": doc.title,
		"description": doc.notes,
		"recurrence": [doc.rrule] if doc.repeat_this_event and doc.rrule else [],
	}
	event.update(
		format_date_according_to_google_calendar(
			doc.get("all_day", 0), get_datetime(doc.starts_on), get_datetime(doc.ends_on)
		)
	)

	try:
		event = google_calendar.events().insert(calendarId=doc.google_calendar_id, body=event).execute()
		doc.db_set("google_calendar_event_id", event.get("id"), update_modified=False)
		frappe.publish_realtime(
			"event_synced", {"message": _("Event Synced with Google Calendar.")}, user=frappe.session.user
		)
	except HttpError as err:
		frappe.msgprint(f'{_("Google Error")}: {json.loads(err.content)["error"]["message"]}')
		frappe.throw(
			_("Google Calendar - Could not insert event in Google Calendar {0}, error code {1}.").format(
				account.name, err.resp.status
			)
		)


def update_event_in_google_calendar(doc, method=None):
	"""
	Updates Events in Google Calendar if any existing event is modified in Dokos Calendar
	"""
	# Workaround to avoid triggering update when Event is being inserted since
	# creation and modified are same when inserting doc
	if (
		doc.flags.pulled_from_google_calendar
		or doc.modified == doc.creation
		or not doc.sync_with_google_calendar
		or not frappe.db.exists(
			"Google Calendar", {"name": doc.google_calendar, "push_to_google_calendar": 1}
		)
	):
		return

	if doc.sync_with_google_calendar and not doc.google_calendar_event_id:
		# If sync_with_google_calendar is checked later, then insert the event rather than updating it.
		return insert_event_in_google_calendar(doc)

	google_calendar, dummy = get_google_calendar_object(doc.google_calendar)

	try:
		event = (
			google_calendar.events()
			.get(calendarId=doc.google_calendar_id, eventId=doc.google_calendar_event_id)
			.execute()
		)
		event["summary"] = doc.title
		event["description"] = doc.notes
		event["recurrence"] = [doc.rrule] if doc.repeat_this_event and doc.rrule else []
		event["status"] = "cancelled" if doc.status == "Cancelled" else "confirmed"
		event.update(
			format_date_according_to_google_calendar(
				doc.get("all_day", 0), get_datetime(doc.starts_on), get_datetime(doc.ends_on)
			)
		)

		google_calendar.events().update(
			calendarId=doc.google_calendar_id, eventId=doc.google_calendar_event_id, body=event
		).execute()
		frappe.publish_realtime(
			"event_synced", {"message": _("Event Synced with Google Calendar.")}, user=frappe.session.user
		)
	except HttpError as err:
		frappe.msgprint(f'{_("Google Error")}: {json.loads(err.content)["error"]["message"]}')
		frappe.throw(
			_("Google Calendar - Could not update Event {0} in Google Calendar, error code {1}.").format(
				doc.name, err.resp.status
			)
		)


def delete_event_in_google_calendar(doc, method=None):
	"""
	Delete Events from Google Calendar if Resource Booking is deleted.
	"""

	if (
		not doc.google_calendar_event_id
		or doc.flags.pulled_from_google_calendar
		or not doc.sync_with_google_calendar
		or not frappe.db.exists(
			"Google Calendar", {"name": doc.google_calendar, "push_to_google_calendar": 1}
		)
	):
		return

	google_calendar, account = get_google_calendar_object(doc.google_calendar)

	try:
		event = (
			google_calendar.events()
			.get(calendarId=doc.google_calendar_id, eventId=doc.google_calendar_event_id)
			.execute()
		)
		event["recurrence"] = None
		event["status"] = "cancelled"

		google_calendar.events().update(
			calendarId=doc.google_calendar_id, eventId=doc.google_calendar_event_id, body=event
		).execute()
	except HttpError as err:
		frappe.msgprint(f'{_("Google Error")}: {json.loads(err.content)["error"]["message"]}')
		frappe.msgprint(
			_("Google Calendar - Could not delete Event {0} from Google Calendar, error code {1}.").format(
				doc.name, err.resp.status
			)
		)


@frappe.whitelist()
def get_corresponding_party(user):
	customers, leads = get_linked_customers(user)
	party_type = party_name = None
	if customers:
		party_type = "Customer"
		party_name = customers[0]

	elif leads:
		party_type = "Lead"
		party_name = leads[0]

	return party_type, party_name


def move_booking_with_event(doc, method):
	if not frappe.db.exists("Resource Booking", {"event": doc.name}):
		return

	doc_before_save = doc.get_doc_before_save()
	if doc_before_save and getdate(doc_before_save.starts_on) != getdate(doc.starts_on):
		days = date_diff(doc.starts_on, doc_before_save.starts_on)
		frappe.msgprint(
			msg=_("Would you like to move the associated resource bookings from {0} days ?").format(days),
			title=_("Associated bookings"),
			primary_action={
				"server_action": "erpnext.venue.doctype.resource_booking.resource_booking.offset_linked_bookings",
				"args": {"event": doc.name, "offset": days},
				"hide_on_success": True,
				"label": _("Offset bookings"),
			},
		)


def offset_linked_bookings(args):
	parsed_args: dict = frappe.parse_json(args)  # type: ignore
	event = parsed_args.get("event")
	offset = parsed_args.get("offset") or 0

	if not event:
		return

	bookings = frappe.get_all(
		"Resource Booking", filters={"event": event}, fields=["name", "starts_on", "ends_on"]
	)

	for booking in bookings:
		try:
			doc: ResourceBooking = frappe.get_doc("Resource Booking", booking.name)  # type: ignore
			doc.starts_on = add_to_date(booking.starts_on, days=offset, as_datetime=True)
			doc.ends_on = add_to_date(booking.ends_on, days=offset, as_datetime=True)
			doc.flags.ignore_permissions = True
			doc.save()
		except ExceptionTooManyBookings:
			frappe.msgprint(
				msg=_(
					"Booking for {0} ({1}) could not be offset because it overlaps with existing bookings on the same slot"
				).format(doc.booking_resource, doc.name),
				alert=True,
				indicator="red",
				realtime=True,
			)


@frappe.whitelist()
def get_booking_count(resource=None, starts_on=None, ends_on=None):
	if not resource:
		return

	if not starts_on:
		starts_on = now_datetime()
	if not ends_on:
		ends_on = starts_on

	starts_on, ends_on = get_datetime(starts_on), get_datetime(ends_on)
	assert starts_on and ends_on

	simultaneous_bookings_enabled = frappe.db.get_single_value(
		"Booking Settings", "enable_simultaneous_booking"
	)
	booking_resource = frappe.get_doc("Booking Resource", resource)

	if simultaneous_bookings_enabled:
		capacity = cint(booking_resource.get("simultaneous_bookings_allowed"))  # type: ignore
	else:
		capacity = 1

	# Because the query is datetime-inclusive, exclude every result that:
	# - ends on the start of the range
	# - starts on the end of the range
	one_sec = timedelta(seconds=1)
	events = _get_events(starts_on + one_sec, ends_on - one_sec, resource=booking_resource)
	current = len(events)

	return {"capacity": capacity, "current": current, "remaining": capacity - current}


# def get_simultaneous_bookings(scheduled_items, timeslot, simultaneous_bookings=None):
# 	import itertools
# 	from operator import itemgetter
# 	count = 0
# 	if cint(simultaneous_bookings) > 1:
# 		sorted_schedule = sorted(scheduled_items, key=itemgetter("starts_on"))
# 		for key, group in itertools.groupby(sorted_schedule, key=lambda x: x["starts_on"]):
# 			group_count = 0
# 			for slot in group:
# 				if get_datetime(timeslot[1]) > slot.get("starts_on") and get_datetime(timeslot[0]) < slot.get(
# 					"ends_on"
# 				):
# 					group_count += 1
# 			count = max(count, group_count)
# 	return count
