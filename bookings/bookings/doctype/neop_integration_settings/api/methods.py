# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import frappe
from frappe.utils.data import get_datetime

from bookings.bookings.doctype.neop_integration_settings.api.full import NeopApi
from bookings.bookings.doctype.neop_integration_settings.api.types import NeopReservationId

if TYPE_CHECKING:
	from bookings.bookings.doctype.neop_integration_settings.neop_integration_settings import (
		NeopIntegrationSettings,
	)


def code_reservation(doc: Any, api: NeopApi | None = None):
	if isinstance(doc, tuple):
		doc = frappe.get_doc(*doc)
	if not doc.get("neop_reservation_id"):
		return
	if known_code := doc.get("neop_access_code"):
		return known_code
	with _use_api(api) as api:
		code = api.code_reservation(NeopReservationId.from_string(doc.get("neop_reservation_id")))
		_set_value("Resource Booking", doc.name, {"neop_access_code": code})
		return code


def edit_reservation(doc: Any, api: NeopApi | None = None):
	if isinstance(doc, tuple):
		doc = frappe.get_doc(*doc)
	if not doc.get("neop_reservation_id") or not doc.starts_on or not doc.ends_on:
		return

	title = str(doc.title) or str(doc.name)
	starts_on = get_datetime(doc.starts_on)
	ends_on = get_datetime(doc.ends_on)
	assert starts_on and ends_on

	with _use_api(api) as api:
		ids = NeopReservationId.from_string(doc.get("neop_reservation_id"))
		api.edit_reservation(ids=ids, name=title, start=starts_on, end=ends_on)


def new_reservation(doc: Any, api: NeopApi | None = None):
	if isinstance(doc, tuple):
		doc = frappe.get_doc(*doc)
	if not doc.get("neop_area_id") or not doc.starts_on or not doc.ends_on:
		return

	area_id = str(doc.get("neop_area_id"))
	title = str(doc.title) or str(doc.name)
	starts_on = get_datetime(doc.starts_on)
	ends_on = get_datetime(doc.ends_on)
	assert starts_on and ends_on

	with _use_api(api) as api:
		resa = api.new_reservation(area=area_id, name=title, start=starts_on, end=ends_on)
		resa_full_id = NeopReservationId.from_reservation(resa).to_string()
		if not resa_full_id:
			raise Exception("Failed to insert Neop reservation")
		_set_value("Resource Booking", doc.name, {"neop_reservation_id": resa_full_id})
		return resa_full_id


def delete_reservation(doc: Any, api: NeopApi | None = None):
	if isinstance(doc, tuple):
		doc = frappe.get_doc(*doc)

	neop_reservation_id: str = doc.get("neop_reservation_id")  # type: ignore
	if not neop_reservation_id:
		return

	with _use_api(api) as api:
		api.delete_reservation(NeopReservationId.from_string(neop_reservation_id))
		_set_value(
			"Resource Booking",
			doc.name,
			{
				# "neop_area_id": "",  # Keep the value because it's via fetch_from
				"neop_reservation_id": "",
				"neop_access_code": "",
			},
		)
		return True


@contextmanager
def _use_api(api: NeopApi | None = None):
	save_token_commit = api is None
	if not api:
		settings: "NeopIntegrationSettings" = frappe.get_single("Neop Integration Settings")  # type: ignore
		api = settings.get_api()
	yield api
	if save_token_commit:
		settings.update_token_commit(api.last_token)


def _set_value(dt: str, dn: str, vals: dict):
	doc = frappe.get_doc(dt, dn)
	doc.db_set(vals, notify=True)
