# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from dataclasses import dataclass
from typing import Literal

import frappe
import requests

from bookings.bookings.doctype.neop_integration_settings.api.types import ExpiredTokenError


@dataclass
class NeopApiBase:
	api_user: str
	api_password: str
	last_token: str = ""
	api_url: str = "https://neop.site/api/ext"

	def _log(self, txt: str):
		if not frappe.conf.neop_logging_enabled:
			return
		frappe.logger("neop_integration").info(txt)

	def _get_url(self, path: str):
		if not path.startswith("/"):
			raise ValueError("path must start with a /")
		return self.api_url + path

	def _login(self) -> str:
		"""Return a temporary authentication token."""
		self._log("login")
		res = requests.request(
			"POST",
			self._get_url("/login"),
			data={
				"pseudo": self.api_user,
				"password": self.api_password,
			},
		)
		self._check(res)
		try:
			self.last_token = res.json().get("token")
			self._log(f"Refreshed API Token: ...{self.last_token[-16:]}")
			return self.last_token
		except Exception:
			self.last_token = ""
			raise

	def _auth(self):
		return self.last_token or self._login()

	def _reauth(self):
		self.last_token = ""
		return self._login()

	def _check(self, res: requests.Response) -> requests.Response:
		try:
			res.raise_for_status()
		except requests.HTTPError:
			if self._is_bad_auth_token(res):
				self._log(f"Expired token: ...{self.last_token[-16:]}")
				raise ExpiredTokenError
			else:
				self._log(f"{res.status_code} {res.text}")
			raise
		return res

	def _is_bad_auth_token(self, res: requests.Response) -> bool:
		try:
			if res.status_code == 401 and "Bad X-Auth-Token !" in res.text:
				if str(res.json().get("error")).strip() == "Bad X-Auth-Token !":
					return True
			if res.status_code == 401 and "token expired !" in res.text:
				if str(res.json().get("error")).strip() == "token expired !":
					return True
		except Exception:
			pass
		return False

	def request(
		self,
		method: Literal["GET", "POST", "DELETE", "PUT"],
		path: str,
		data: dict | None = None,
		json: dict | None = None,
		retry_index=0,
	):
		headers = {"X-Auth-Token": self._auth()}
		self._log(
			f"request: {method} {path} ...{headers['X-Auth-Token'][-16:]} {data} {json} [try #{retry_index}]"
		)

		try:
			res = requests.request(method, self._get_url(path), headers=headers, data=data, json=json)
			self._log(f"-> {res.status_code} {res.text}")
			self._check(res)
		except ExpiredTokenError:
			if retry_index:
				raise
			self._reauth()
			return self.request(method=method, path=path, data=data, json=json, retry_index=retry_index + 1)

		return res
