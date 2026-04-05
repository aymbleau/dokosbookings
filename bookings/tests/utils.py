# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from erpnext.setup.setup_wizard.operations.install_fixtures import (
	get_preset_records,
	make_records,
)
from erpnext.tests.utils import ERPNextTestSuite

from bookings.install import add_custom_fields


class BootStrapTestData:
	def __init__(self):
		add_custom_fields()
		self.make_master_data()

	def make_master_data(self):
		if frappe.db.exists("Territory", "France"):
			return
		self.make_uoms()
		presets = get_preset_records("France")
		make_records(presets)

		self.make_recurrence_periods()
		self.make_company()
		self.make_cost_centers()
		self._set_company_default_accounts("Mappemonde")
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
					"create_chart_of_accounts_based_on": "Standard Template",
					"chart_of_accounts": "Standard",
				}
			).insert(ignore_permissions=True)
		frappe.db.set_default("company", "Mappemonde")

	def _set_company_default_accounts(self, company_name):
		updates = {}

		round_off = frappe.db.get_value(
			"Account", {"account_name": "Round Off", "company": company_name, "is_group": 0}
		)
		if round_off and not frappe.db.get_value("Company", company_name, "round_off_account"):
			updates["round_off_account"] = round_off

		cost_center = frappe.db.get_value("Cost Center", {"is_group": 0, "company": company_name})
		if cost_center and not frappe.db.get_value("Company", company_name, "round_off_cost_center"):
			updates["round_off_cost_center"] = cost_center

		for field, value in updates.items():
			frappe.db.set_value("Company", company_name, field, value)

	def make_uoms(self):
		records = [
			{"doctype": "UOM", "uom_name": "Minute"},
			{"doctype": "UOM", "uom_name": "Day"},
			{"doctype": "UOM", "uom_name": "Month"},
			{"doctype": "UOM", "uom_name": "Unit"},
		]
		self.make_records(["uom_name"], records)

	def make_recurrence_periods(self):
		records = [
			{
				"doctype": "Recurrence Period",
				"title": "Daily",
				"billing_interval": "Day",
				"periodicity": "Day",
				"billing_interval_count": 1,
			},
			{
				"doctype": "Recurrence Period",
				"title": "Monthly",
				"billing_interval": "Month",
				"periodicity": "Month",
				"billing_interval_count": 1,
			},
		]
		self.make_records(["title"], records)

	def make_cost_centers(self):
		company_name = "Mappemonde"
		abbr = "MPM"
		if frappe.db.get_value("Cost Center", {"is_group": 0, "company": company_name}):
			return
		for cc in [
			{
				"cost_center_name": company_name,
				"company": company_name,
				"is_group": 1,
				"parent_cost_center": None,
			},
			{
				"cost_center_name": "Main",
				"company": company_name,
				"is_group": 0,
				"parent_cost_center": f"{company_name} - {abbr}",
			},
		]:
			cc["doctype"] = "Cost Center"
			doc = frappe.get_doc(cc)
			doc.flags.ignore_permissions = True
			if cc["cost_center_name"] == company_name:
				doc.flags.ignore_mandatory = True
			doc.insert(ignore_if_duplicate=True)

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


class BookingsTestSuite(ERPNextTestSuite):
	"""Base class for Bookings integration test suites"""

	pass
