# Copyright (c) 2021, Dokos SAS and Contributors
# License: MIT. See LICENSE

from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.desk.doctype.event.event import Event
from frappe.model.document import Document
from frappe.utils import cint, is_desk, now_datetime, time_diff_in_minutes

if TYPE_CHECKING:
	from frappe.core.doctype.file.file import File

	from bookings.bookings.utils.pricing import RegistrationPrice


class EventIsFull(frappe.ValidationError):
	@classmethod
	def throw(cls):
		frappe.throw(_("This event is fully booked."), cls)


class EventIsOverbooked(frappe.ValidationError):
	@classmethod
	def throw(cls):
		frappe.throw(_("This event is overbooked."), cls)

	@classmethod
	def throw_desk(cls):
		frappe.throw(
			_(
				"This event is overbooked. Either increase the number of maximum registrations, or cancel some registrations."
			),
			cls,
		)


class RegistrationClosed(frappe.ValidationError):
	@classmethod
	def throw(cls, cutoff: int):
		frappe.throw(
			_("Registration for this event closes {0} before it starts.").format(
				frappe.format(cutoff, "Duration")
			),
			cls,
		)


class PaidRegistrationFormNotSupported(frappe.ValidationError):
	@classmethod
	def throw(cls, web_form: str):
		frappe.throw(
			_(
				"The web form {0} accepts payments. Paid registration through a web form is no longer supported for events: set a Registration Item instead."
			).format(frappe.bold(web_form)),
			cls,
			title=_("Not supported"),
		)


def is_paid_registration_form(web_form: str | None) -> bool:
	"""Whether this Web Form charges the visitor (« Accept Payment », added by the payments app)."""
	if not web_form:
		return False
	return bool(frappe.get_cached_doc("Web Form", web_form).get("accept_payment"))


def get_registration_cutoff(event: "DokosEvent | dict | str") -> int:
	"""Registration cutoff in seconds: Event-level override if set, else the Booking Settings default."""
	if isinstance(event, dict | Document):
		event_cutoff = event.get("registration_cutoff")
	else:
		event_cutoff = frappe.db.get_value("Event", event, "registration_cutoff")

	if event_cutoff not in (None, ""):
		return cint(event_cutoff)
	return cint(frappe.get_cached_value("Booking Settings", "Booking Settings", "registration_cutoff"))


def is_registration_closed(starts_on, cutoff_seconds: int) -> bool:
	if not cutoff_seconds or not starts_on:
		return False
	return time_diff_in_minutes(starts_on, now_datetime()) < (cutoff_seconds / 60)


class DokosEvent(Event):
	def validate(self):
		super().validate()
		self.validate_remaining_capacity()
		self.validate_image_is_public()
		self.validate_registration_form()
		self.clear_amount_if_no_webform()

	def validate_registration_form(self):
		if not is_paid_registration_form(self.registration_form):
			return
		if self.is_new() or self.has_value_changed("registration_form"):
			PaidRegistrationFormNotSupported.throw(self.registration_form)
		if is_desk():
			# Events set up before the change keep working: warn, do not block their edition
			frappe.msgprint(
				_(
					"The web form {0} accepts payments. Paid registration through a web form is no longer supported for events: set a Registration Item instead."
				).format(frappe.bold(self.registration_form)),
				indicator="orange",
				alert=True,
			)

	def validate_image_is_public(self):
		if str(self.image or "").startswith("/private/"):
			try:
				file_name = frappe.get_value("File", {"is_private": True, "file_url": self.image})
				file: File = frappe.get_doc("File", file_name)
				file.is_private = False
				file.save()
				self.image = file.file_url
				msg = _("The image of this event was made public to be displayed correctly on the website.")
				frappe.msgprint(msg, alert=True, indicator="green")
			except FileExistsError:
				raise

	def validate_remaining_capacity(self):
		capacity_info = get_capacity_info(self)
		if capacity_info["allow_registrations"] and capacity_info["overbooking"]:
			EventIsOverbooked.throw_desk()

	def get_registration_price(
		self, customer: str | None = None, company: str | None = None
	) -> "RegistrationPrice":
		"""Per-unit price of a registration, as the cart charges it.

		Paid events bill a Registration Item and have no `registration_amount`:
		read the Item price, not only `registration_amount`.
		"""
		from bookings.bookings.utils.pricing import RegistrationPrice

		return RegistrationPrice.for_event(
			self.get("registration_item_code"),
			self.get("registration_amount"),
			customer=customer,
			company=company,
		)

	def clear_amount_if_no_webform(self):
		if not self.registration_form:
			self.registration_amount = 0

	def get_context(self, context):
		# no_cache show_sidebar show_close_button content event_style attachments
		super().get_context(context)

		context.no_cache = 1  # Override caching from Frappe's Event
		context.template = "/bookings/doctype/event_registration/event/templates/event.html"
		context.image_design = "icon"

		if frappe.session.user != "Guest":
			context.is_registered = frappe.db.exists(
				"Event Registration", dict(user=frappe.session.user, event=self.name, docstatus=1)
			)
			context.my_registrations = frappe.get_all(
				"Event Registration",
				fields=["name", "docstatus", "amount", "first_name", "last_name", "payment_status"],
				filters=dict(user=frappe.session.user, event=self.name),
			)
			context.show_registration_list = len(context.my_registrations) > 0
			if context.my_registrations and context.my_registrations[0].docstatus == 1:
				# Hide registration list if there is only one registration and it is confirmed
				context.show_registration_list = False

		context.allow_cancellations = self.allow_cancellations
		context.accept_payment = False
		context.event_capacity_info = get_capacity_info(self) or {"error": "could not compute capacity info"}

		from frappe.utils import format_datetime, format_duration, formatdate

		context.event_meta = []
		shown_fields = ["max_number_of_registrations"]
		for k in shown_fields:
			df = self.meta.get_field(k)
			val = self.get(k)
			label = _(df.label, None, df.parent)

			if k == "max_number_of_registrations":
				if context.event_capacity_info["has_limit"]:
					context.event_meta.append(
						{"label": _("{0} seats").format(context.event_capacity_info["limit"])}
					)
				continue
			elif df.fieldtype == "Date":
				val = formatdate(val)
			elif df.fieldtype == "Datetime":
				val = format_datetime(val)
			elif df.fieldtype == "Duration":
				val = format_duration(val)

			context.event_meta.append({"key": df.fieldname, "label": label, "value": val})

		context.event_tags = frappe.get_all(
			"Tag Link", filters={"document_type": "Event", "document_name": self.name}, pluck="tag"
		)

		if self.registration_form:
			web_form = frappe.get_doc("Web Form", self.registration_form)
			context.registration_url = f"/{web_form.route}/new?event={self.name}"

			if getattr(web_form, "accept_payment", None):
				context.accept_payment = True
		else:
			context.registration_url = ""

			fields = []
			for field in frappe.get_meta("Event Registration").fields:
				if field.permlevel > 0 or field.fieldname == "amended_from":
					continue
				if field.fieldname == "qty" and not self.allow_multiple_registrations:
					continue

				field.label = _(field.label)
				fields.append(field)

			context.registration_form = frappe.as_json(fields)

		from frappe.utils.user import is_system_user

		context.can_edit_event = is_system_user() and self.has_permission("write")


from typing import Literal, TypedDict


class CapacityInfo(TypedDict):
	allow_registrations: bool
	is_full: bool
	has_limit: bool
	current: int
	overbooking: int
	free: int | Literal["Infinity"]  # "Infinity" as a string because of JSON parsing
	limit: int | Literal["Infinity"]
	registration_closed: bool


@frappe.whitelist()
def get_capacity_info(event: DokosEvent | str) -> CapacityInfo | None:
	from pypika import functions as fn

	fields = [
		"name",
		"published",
		"allow_registrations",
		"max_number_of_registrations",
		"starts_on",
		"registration_cutoff",
	]
	if isinstance(event, DokosEvent):
		event_info = {k: event.get(k) for k in fields}
	elif isinstance(event, str):
		event_info = frappe.db.get_value("Event", event, fields, as_dict=True)
	else:
		raise frappe.exceptions.InvalidNameError(repr(event))

	if not event_info:
		return None

	allow_registrations = bool(event_info["allow_registrations"] and event_info["published"])
	max_number_of_registrations = int(event_info["max_number_of_registrations"] or 0)

	ER = frappe.qb.DocType("Event Registration")
	query = (
		frappe.qb.select(fn.Sum(ER.qty))
		.from_(ER)
		.where(ER.event == event_info["name"])
		.where(ER.docstatus == 1)
	)
	count = query.run()[0][0]
	count = int(count) if count else 0
	infinity = "Infinity"

	if max_number_of_registrations == 0:  # no limit
		free = infinity
		overbooking = 0
	elif count <= max_number_of_registrations:  # normal
		free = max_number_of_registrations - count
		overbooking = 0
	else:  # overbooked
		free = 0
		overbooking = count - max_number_of_registrations

	cutoff = get_registration_cutoff(event_info)

	return {
		"allow_registrations": allow_registrations,
		"current": count,
		"free": free,
		"overbooking": overbooking,
		"is_full": free == 0,
		"has_limit": max_number_of_registrations > 0,
		"limit": max_number_of_registrations or infinity,
		"registration_closed": is_registration_closed(event_info["starts_on"], cutoff),
	}


def get_event_registration_price(event: str) -> frappe._dict:
	"""Jinja method: public per-unit price of a registration to `event`.

	Templates get documents as plain dicts, without the `DokosEvent` methods.
	"""
	doc: DokosEvent = frappe.get_cached_doc("Event", event)  # type: ignore
	return doc.get_registration_price().as_dict()


@frappe.whitelist()
def get_registrant_emails(event: str) -> list[str]:
	"""Return deduplicated emails of all confirmed (submitted) registrants for an event."""
	emails = frappe.get_all(
		"Event Registration",
		filters={"event": event, "docstatus": 1, "email": ("is", "set")},
		pluck="email",
		distinct=True,
	)
	return emails


# def get_list_context(context=None):
# 	context.update(
# 		{
# 			"title": _("Upcoming Events"),
# 			"no_cache": 1,
# 			"no_breadcrumbs": True,
# 			"show_sidebar": frappe.session.user != "Guest",
# 			"get_list": get_events_list,
# 			"row_template": "desk/doctype/event/templates/event_row.html",
# 			"header_action": frappe.render_template(
# 				"desk/doctype/event/templates/event_list_action.html", {}
# 			),
# 			"base_scripts": ["events-portal.bundle.js", "controls.bundle.js"],
# 		}
# 	)
