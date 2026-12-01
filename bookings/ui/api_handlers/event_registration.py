from dataclasses import dataclass
from operator import itemgetter
from typing import Any

import frappe
from frappe import _
from frappe.core.doctype.docfield.docfield import DocField
from frappe.desk.doctype.event.event import Event
from frappe.model import data_fieldtypes
from frappe.model.docstatus import DocStatus
from frappe.query_builder import Order
from frappe.query_builder.functions import Coalesce
from frappe.utils import is_desk
from frappe.utils.data import now_datetime, sbool
from frappe.website.doctype.web_form.web_form import WebForm
from frappe.website.doctype.web_form.web_form import accept as _webform_accept
from frappe.website.doctype.web_form_field.web_form_field import WebFormField

from bookings.bookings.doctype.event_registration.event.event import (
	get_registration_cutoff,
	is_registration_closed,
)
from bookings.bookings.doctype.event_registration.event_registration import (
	register_to_event as _register_to_event,
)
from bookings.bookings.shopping_cart.cart import update_cart
from bookings.ui.types import form_field_t, form_t
from bookings.ui.utils import ui_get_event, ui_get_party


@dataclass
class _Info:
	form: form_t
	event: Event
	registration_item_code: str | None


@frappe.whitelist(allow_guest=True)
def get_event_registration_form(event: str):
	user = {}
	if frappe.session.user != "Guest":
		user = frappe.get_doc("User", str(frappe.session.user))

	info = _get_info(event)

	data = {key: user.get(key) for key in _get_allowed_fields(info.form) if user.get(key)}
	data["event"] = info.event.name
	return {
		"data": data,
		"form": info.form,
	}


@frappe.whitelist(allow_guest=True)  # nosemgrep
def register_to_event(**data):
	info = _get_info(data.pop("event", None))

	if web_form_name := info.event.get("registration_form"):
		doc = _webform_accept(web_form_name, {**data, "event": info.event.name})
	else:
		user = frappe.session.user
		if user == "Guest":
			user = ""
		doc = frappe.get_doc(
			{
				**data,
				"doctype": "Event Registration",
				"event": info.event.name,
				"user": user,
			}
		)

		doc.flags.ignore_permissions = True
		doc.save()

	if not doc or not doc.get("name"):
		frappe.throw("Erreur")

	if info.registration_item_code:
		# Only submit registration on transaction submit
		update_cart(info.registration_item_code, qty=1, event_registration=doc.get("name"))
	elif doc.get("docstatus") == DocStatus.draft():
		# A web form submits the registration itself, through Event Registration.on_webform_save
		doc.submit()


@frappe.whitelist()
def list_event_registrations(
	doctype: str | None = None,
	fields: str | list | None = None,
	filters: str | dict | None = None,
	limit_start: int | str | None = 0,
	limit_page_length: int | str | None = 25,
	**kwargs,
) -> list[dict[str, Any]]:
	"""List event registrations for the current user.

	Compatible with createListResource. Accepts a ``filter_type`` key
	inside ``filters`` ("upcoming" or "past") to split by event date.
	"""
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	filters = dict(filters or {})  # type: ignore
	filter_type = filters.pop("filter_type", "upcoming")

	ER = frappe.qb.DocType("Event Registration")
	Evt = frappe.qb.DocType("Event")

	conditions = ER.user == frappe.session.user
	if p := ui_get_party():
		if p.doctype == "Customer":
			conditions |= ER.customer == p.name

	query = (
		frappe.qb.from_(ER)
		.left_join(Evt)
		.on(ER.event == Evt.name)
		.select(
			ER.name,
			ER.docstatus,
			ER.amount,
			ER.first_name,
			ER.last_name,
			ER.payment_status,
			ER.event,
			ER.creation,
			Evt.subject.as_("event_subject"),
			Evt.starts_on.as_("event_starts_on"),
			Evt.ends_on.as_("event_ends_on"),
		)
		.where(conditions)
	)

	event_end = Coalesce(Evt.ends_on, Evt.starts_on)

	if filter_type == "past":
		query = query.where(event_end < now_datetime())
		query = query.orderby(Evt.starts_on, order=Order.desc)
	else:
		query = query.where(event_end >= now_datetime())
		query = query.where(ER.docstatus != 2)
		query = query.orderby(Evt.starts_on, order=Order.asc)

	offset = int(limit_start) if limit_start else 0
	limit = int(limit_page_length) if limit_page_length else 25

	query = query.orderby(ER.name, order=Order.desc).limit(limit).offset(offset)

	return query.run(as_dict=True)


EXTRAS = {
	"event": {
		"fieldtype": "Hidden",
	},
	"first_name": {
		"autocomplete": "given-name",
	},
	"last_name": {
		"autocomplete": "family-name",
	},
	"email": {
		"fieldtype": "Email",
		"autocomplete": "email",
	},
}


def _get_allowed_fields(form):
	return [df.get("fieldname") for df in form["fields"] if df.get("fieldname")]


def _get_field_from_df(df: DocField | WebFormField) -> form_field_t:
	return _get_field_as_dict(df, EXTRAS.get(df.fieldname or ""))


def _get_field_as_dict(df: DocField | WebFormField, extras: dict | None = None) -> form_field_t:
	return {
		"default": df.default,
		"fieldname": df.fieldname,
		"fieldtype": df.fieldtype,
		"label": _(df.label or df.fieldname, context="Event Registration") or "",
		"options": df.options,
		"required": sbool(df.reqd),
		**(extras or {}),
	}  # type: ignore


def _get_info(event_id: str) -> _Info:
	df: "DocField | WebFormField"

	event = ui_get_event(event_id)

	# Validate specific checks to registration
	if not event.get("published"):
		frappe.throw("Not published")
	elif not event.get("allow_registrations"):
		frappe.throw("Does not allow registrations")
	elif frappe.session.user == "Guest" and event.get("disable_guest_registration"):
		frappe.throw("Guest cannot register")
	elif not is_desk() and is_registration_closed(event.get("starts_on"), get_registration_cutoff(event)):
		frappe.throw(_("Registration for this event is closed."))

	meta = frappe.get_meta("Event Registration")
	required_fieldnames: list[str] = [df.fieldname for df in meta.fields if df.reqd and df.fieldname]
	fields: list[form_field_t] = []

	registration_item_code = None
	if event.get("registration_item_code"):
		# The item might have a non-zero rate based on the customer, require a quotation + login
		registration_item_code = event.get("registration_item_code")

	if web_form_name := event.get("registration_form"):
		web_form: "WebForm" = frappe.get_cached_doc("Web Form", web_form_name)  # type: ignore
		for df in web_form.web_form_fields:
			# The portal form renders any other layout or display row as an empty input
			if df.fieldtype not in (*data_fieldtypes, "Section Break"):
				continue
			fields.append(_get_field_from_df(df))

		if web_form.get("accept_payment"):
			frappe.throw(
				_(
					"Online registration is not available for this event. Please contact the organizer to register."
				)
			)

	existing_fieldnames = set(map(itemgetter("fieldname"), fields))
	missing_fieldnames = (fn for fn in required_fieldnames if fn not in existing_fieldnames)
	for fieldname in missing_fieldnames:
		df = meta.get_field(fieldname)  # type: ignore
		fields.append(_get_field_from_df(df))

	form: form_t = {
		"fields": fields,
		"buttons": {
			"save": _("Add to Cart") if registration_item_code else _("Register"),
		},
		"endpoints": {
			"save": "bookings.ui.api.register_to_event",
		},
	}

	return _Info(form, event, registration_item_code)
