# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from datetime import datetime

from bookings.bookings.doctype.neop_integration_settings.api.base import NeopApiBase
from bookings.bookings.doctype.neop_integration_settings.api.types import (
	NeopReservationId,
	neop_espace_t,
	neop_reservation_t,
)


class NeopApi(NeopApiBase):
	def _format_datetime_utc(self, dt: datetime):
		from frappe.utils.data import get_system_timezone
		from pytz import timezone

		if not dt.tzinfo:
			tzinfo = timezone(get_system_timezone())
			dt = tzinfo.localize(dt)
		dt = dt.astimezone(timezone("UTC"))
		return dt.isoformat(sep="T", timespec="seconds")

	def new_reservation(
		self, area: int | str, name: str, start: datetime, end: datetime
	) -> neop_reservation_t:
		"""Start and End datetime specified in system timezone"""
		return self.request(
			"POST",
			f"/{area or '?'}/new_reservation",
			json={
				"name": name,
				"start": self._format_datetime_utc(start),
				"end": self._format_datetime_utc(end),
			},
		).json()

	def edit_reservation(
		self, ids: NeopReservationId, name: str, start: datetime, end: datetime
	) -> neop_reservation_t:
		"""Start and End datetime specified in system timezone"""
		return self.request(
			"PUT",
			f"/{ids.area or '?'}/edit_reservation/{ids.reservation}",
			json={
				"name": name,
				"start": self._format_datetime_utc(start),
				"end": self._format_datetime_utc(end),
			},
		).json()

	def code_reservation(self, ids: NeopReservationId) -> str:
		response = self.request(
			"GET",
			f"/{ids.area}/code_reservation/{ids.reservation}",
		).json()
		return response["code"]

	def delete_reservation(self, ids: NeopReservationId):
		return self.request(
			"DELETE",
			f"/{ids.area}/delete_reservation/{ids.reservation}",
		).json()

	def list_espaces(self) -> list[neop_espace_t]:
		return self.request("GET", "/list_espaces").json()
