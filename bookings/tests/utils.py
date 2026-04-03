# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase


class BootStrapTestData:
	def __init__(self):
		self.make_master_data()

	def make_master_data(self):
		self.make_uoms()
		self.make_company()
		self.make_booking_settings()
		frappe.db.commit()  # nosemgrep

	def make_company(self):
		if not frappe.db.exists("Company", "Mappemonde"):
			frappe.get_doc(
				{
					"doctype": "Company",
					"company_name": "Mappemonde",
					"abbr": "MPM",
					"default_currency": "EUR",
					"country": "France",
				}
			).insert(ignore_permissions=True)

	def make_uoms(self):
		records = [
			{"doctype": "UOM", "uom_name": "Minute"},
		]
		self.make_records(["uom_name"], records)

	def make_booking_settings(self):
		if not frappe.db.get_single_value("Booking Settings", "minute_uom"):
			frappe.db.set_single_value("Booking Settings", "minute_uom", "Minute")
		if not frappe.db.get_single_value("Booking Settings", "enable_simultaneous_booking"):
			frappe.db.set_single_value("Booking Settings", "enable_simultaneous_booking", 1)

	def make_records(self, key, records):
		doctype = records[0].get("doctype")

		def get_filters(record):
			return {k: record.get(k) for k in key}

		for x in records:
			filters = get_filters(x)
			if not frappe.db.exists(doctype, filters):
				frappe.get_doc(x).insert()


BootStrapTestData()


class BookingsTestSuite(IntegrationTestCase):
	"""Base class for Bookings integration test suites"""

	pass
