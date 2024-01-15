# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class BookingResource(Document):
	def on_update(self):
		self.check_item()

	def check_item(self):
		if not self.item:
			self.create_item()
			self.synchronize_item()
		else:
			self.synchronize_item()

	def create_item(self):
		pass

	def synchronize_item(self):
		pass