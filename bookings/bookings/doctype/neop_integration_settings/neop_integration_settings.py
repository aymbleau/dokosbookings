# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from bookings.bookings.doctype.neop_integration_settings.api.full import NeopApi
from bookings.bookings.doctype.neop_integration_settings.api.methods import (
	code_reservation,
	delete_reservation,
	edit_reservation,
	new_reservation,
)


class NeopIntegrationSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		api_password: DF.Password | None
		api_user: DF.Data | None
		enabled: DF.Check
		last_auth_token: DF.Password | None
		last_sync: DF.Data | None
	# end: auto-generated types

	def validate(self):
		self.neop_add_custom_fields(enabled=bool(self.enabled))

		if self.enabled:
			self.get_api()._reauth()  # Check that API works

		self.toggle_background_job()

	def toggle_background_job(self):
		try:
			background_job_method = "bookings.bookings.doctype.neop_integration_settings.api.job.sync"
			background_job_name: str | None = frappe.db.exists(
				"Scheduled Job Type", {"method": background_job_method}
			)  # type: ignore
			if background_job_name:
				job = frappe.get_doc("Scheduled Job Type", background_job_name)
				if bool(job.get("stopped")) == bool(self.enabled):
					job.set("stopped", not self.enabled)
					job.save(ignore_permissions=True)
		except Exception:
			frappe.log_error()

	def neop_add_custom_fields(self, enabled=True):
		from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

		fields = {
			"Booking Resource": [
				{
					"fieldname": "neop_integration_tab",
					"fieldtype": "Tab Break",
					"hidden": not enabled,
					"label": "Neop Integration",
					"insert_after": "append",
					"module": "Bookings",
				},
				{
					"fieldname": "neop_area_id",
					"fieldtype": "Select",
					"options": "",
					"label": "Neop Area ID",
					"insert_after": "neop_integration_tab",
					"module": "Bookings",
				},
			],
			"Item Booking": [
				{
					"fieldname": "neop_integration_tab",
					"fieldtype": "Tab Break",
					"hidden": 0,
					"depends_on": "eval:frappe.boot.developer_mode",
					"label": "Neop Integration",
					"insert_after": "append",
					"module": "Bookings",
				},
				{
					"fieldname": "neop_area_id",
					"fieldtype": "Data",
					"hidden": 0,
					"depends_on": "eval:frappe.boot.developer_mode",
					"label": "Neop Area ID",
					"fetch_from": "booking_resource.neop_area_id",
					"insert_after": "neop_integration_tab",
					"module": "Bookings",
				},
				{
					"fieldname": "neop_reservation_id",
					"fieldtype": "Data",
					"hidden": 0,
					"depends_on": "eval:frappe.boot.developer_mode",
					"label": "Neop Reservation ID",
					"insert_after": "neop_area_id",
					"module": "Bookings",
				},
				{
					"fieldname": "neop_access_code",
					"fieldtype": "Data",
					"hidden": 0,
					"depends_on": "eval:frappe.boot.developer_mode",
					"label": "Neop Access Code",
					"insert_after": "neop_reservation_id",
					"module": "Bookings",
				},
			],
		}
		create_custom_fields(fields, update=True)

	def get_api(self):
		return NeopApi(
			api_user=self.api_user,  # type: ignore
			api_password=self.get_password("api_password", raise_exception=False),  # type: ignore
			last_token=self.get_password("last_auth_token", raise_exception=False),  # type: ignore
		)

	def update_token_commit(self, new_token: str):
		if self.get_password("last_auth_token", raise_exception=False) != new_token:
			from frappe.utils.password import set_encrypted_password

			set_encrypted_password(self.doctype, self.name, new_token, "last_auth_token")
			self.last_auth_token = new_token
			# self.db_set("last_auth_token", new_token, update_modified=True, notify=True, commit=True)


@frappe.whitelist()
def list_areas(txt="", *args, **kwargs):
	if not frappe.has_permission("Booking Resource", "write"):
		return []

	settings: "NeopIntegrationSettings" = frappe.get_single("Neop Integration Settings")  # type: ignore
	api = settings.get_api()
	areas = api.list_espaces()
	settings.update_token_commit(api.last_token)
	return [
		{
			"label": f"{area['name']} ({area['id']})",
			"value": area["id"],
			"description": area["id"],
		}
		for area in areas
	]


def bookings_ui_get_extra_fields(doc: Document):
	if doc.doctype != "Item Booking":
		return
	if not doc.get("neop_area_id"):
		return  # Not synced anyways
	if not frappe.db.get_single_value("Neop Integration Settings", "enabled"):
		return
	if doc.get("status") not in ["Confirmed", "Not confirmed"]:
		return

	resa_id: str | None = doc.get("neop_reservation_id")  # type: ignore
	if not resa_id:
		resa_id = new_reservation(doc)
		doc.db_set("neop_reservation_id", resa_id, commit=True)

	code = doc.get("neop_access_code")
	if not code:
		code = code_reservation(doc)
		doc.db_set("neop_access_code", code, commit=True)

	if code:
		yield {
			"fieldname": "neop_access_code",
			"label": "Neop Access Code",
			"value": code,
		}


def item_booking_before_insert(doc, *args, **kwargs):
	if not frappe.db.get_single_value("Neop Integration Settings", "enabled"):
		return

	if doc.item and not doc.booking_resource:
		booking_resource = frappe.db.get_value(
			"Booking Resource", dict(item=doc.item), ["name", "neop_area_id"], as_dict=True
		)
		if not booking_resource:
			return
		doc.booking_resource = booking_resource.name
		doc.neop_area_id = booking_resource.neop_area_id


def item_booking_on_update(doc: Document, *args, **kwargs):
	if not frappe.db.get_single_value("Neop Integration Settings", "enabled"):
		return

	neop_reservation_id = doc.get("neop_reservation_id")
	if doc.get("neop_area_id") and doc.status not in ["In cart", "Cancelled"]:
		if neop_reservation_id:
			frappe.enqueue(method=edit_reservation, doc=(doc.doctype, doc.name), enqueue_after_commit=True)
		else:
			frappe.enqueue(method=new_reservation, doc=(doc.doctype, doc.name), enqueue_after_commit=True)
	else:
		if neop_reservation_id:
			frappe.enqueue(method=delete_reservation, doc=(doc.doctype, doc.name), enqueue_after_commit=True)
