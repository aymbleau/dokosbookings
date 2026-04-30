# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import json
from typing import TYPE_CHECKING

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

if TYPE_CHECKING:
	from frappe.types import DF


class BookingsUserCreationProgress(Document):
	# begin: auto-generated types
	if TYPE_CHECKING:
		from frappe.types import DF

		completed_on: DF.Datetime | None
		completed_steps: DF.JSON | None
		creation_guide: DF.Link
		last_active_step: DF.Data | None
		user: DF.Link
	# end: auto-generated types

	def get_completed_steps(self) -> list[str]:
		if not self.completed_steps:
			return []
		data = self.completed_steps
		if isinstance(data, str):
			data = json.loads(data)
		return data if isinstance(data, list) else []

	def set_completed_steps(self, steps: list[str]) -> None:
		self.completed_steps = json.dumps(steps)

	def mark_done(self, step_name: str, total_steps: int) -> None:
		steps = self.get_completed_steps()
		if step_name not in steps:
			steps.append(step_name)
		self.set_completed_steps(steps)
		self.last_active_step = step_name
		if len(steps) >= total_steps:
			self.completed_on = now_datetime()
		self.save(ignore_permissions=True)

	def unmark_done(self, step_name: str) -> None:
		steps = self.get_completed_steps()
		if step_name in steps:
			steps.remove(step_name)
		self.set_completed_steps(steps)
		self.completed_on = None
		self.save(ignore_permissions=True)
