# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

from typing import TYPE_CHECKING

import frappe
from frappe.utils.data import now

from bookings.bookings.doctype.neop_integration_settings.api.methods import (
	code_reservation,
	delete_reservation,
	edit_reservation,
	new_reservation,
)

if TYPE_CHECKING:
	from bookings.bookings.doctype.neop_integration_settings.neop_integration_settings import (
		NeopIntegrationSettings,
	)


@frappe.whitelist()
def sync():
	"""Background job"""
	frappe.only_for("System Manager")

	settings: "NeopIntegrationSettings" = frappe.get_single("Neop Integration Settings")  # type: ignore
	if not settings.enabled:
		return settings.toggle_background_job()

	api = settings.get_api()
	# api._reauth()  # HACK: Reauthenticate if needed
	# settings.update_token_commit(api.last_token)

	# 1. Remove all cancelled slots
	# If a slot is cancelled and has been synced, just remove it.
	slots_to_remove = frappe.get_all(
		"Resource Booking",
		filters={
			"neop_reservation_id": ("is", "set"),
			"status": "Cancelled",
		},
		fields=["name", "neop_reservation_id"],
	)
	for doc in slots_to_remove:
		try:
			delete_reservation(doc, api)
		except Exception:
			frappe.log_error(
				title="Neop sync: could not delete reservation",
				reference_doctype="Resource Booking",
				reference_name=doc.name,
			)

	# 2. Collect codes (please keep this task here)
	# This is done at the beginning in order to collect codes from the
	# previous job iteration, and after removing cancelled slots to
	# avoid unnecessary requests.
	slots_to_code = frappe.get_all(
		"Resource Booking",
		filters={
			"neop_area_id": ("is", "set"),
			"neop_reservation_id": ("is", "set"),
			"neop_access_code": ("is", "not set"),
			"ends_on": (">", now()),  # Only get codes for reservations that have not yet ended
		},
		fields=["name", "neop_reservation_id"],
	)
	for doc in slots_to_code:
		try:
			code_reservation(doc, api)
		except Exception:
			frappe.log_error(
				title="Neop sync: could not collect access code",
				reference_doctype="Resource Booking",
				reference_name=doc.name,
			)

	# 3. Insert new slots
	slots_to_insert = frappe.get_all(
		"Resource Booking",
		filters={
			"neop_area_id": ("is", "set"),
			"neop_reservation_id": ("is", "not set"),
			"status": ("in", ["Confirmed", "Not confirmed"]),
			"title": ("is", "set"),
			"starts_on": ("is", "set"),
			"ends_on": ("is", "set"),
		},
		fields=["name", "neop_area_id", "title", "starts_on", "ends_on"],
	)
	for doc in slots_to_insert:
		try:
			new_reservation(doc, api)
		except Exception:
			frappe.log_error(
				title="Neop sync: could not create reservation",
				reference_doctype="Resource Booking",
				reference_name=doc.name,
			)

	# 4. Update changed slots
	slots_to_update = frappe.get_all(
		"Resource Booking",
		filters={
			"neop_area_id": ("is", "set"),
			"neop_reservation_id": ("is", "set"),
			"modified": (">", settings.last_sync),
		},
		fields=["name", "neop_reservation_id", "title", "starts_on", "ends_on"],
	)
	for doc in slots_to_update:
		try:
			edit_reservation(doc, api)
		except Exception:
			frappe.log_error(
				title="Neop sync: could not update reservation",
				reference_doctype="Resource Booking",
				reference_name=doc.name,
			)

	if not any([slots_to_remove, slots_to_code, slots_to_insert, slots_to_update]):
		return api._log("nothing to do")

	settings.update_token_commit(api.last_token)
	settings.db_set("last_sync", now(), notify=True, commit=True)
