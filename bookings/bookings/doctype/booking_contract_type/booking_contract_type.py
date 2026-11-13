# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from erpnext.accounts.doctype.pricing_rule.pricing_rule import get_pricing_rule_for_item
from erpnext.accounts.party import get_default_price_list
from erpnext.stock.get_item_details import get_price_list_rate_for
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, nowdate


class BookingContractType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_contract_deposit.booking_contract_deposit import (
			BookingContractDeposit,
		)
		from bookings.bookings.doctype.booking_contract_resources.booking_contract_resources import (
			BookingContractResources,
		)
		from bookings.bookings.doctype.booking_contract_type_credit_rule.booking_contract_type_credit_rule import (
			BookingContractTypeCreditRule,
		)

		amendment_template: DF.TextEditor | None
		amendment_template_selector: DF.Link | None
		billing_recurrence: DF.Link
		booking_credit_rules: DF.Table[BookingContractTypeCreditRule]
		contract_duration: DF.Int
		contract_template: DF.TextEditor | None
		contract_template_selector: DF.Link | None
		contract_type: DF.Data
		deposits: DF.Table[BookingContractDeposit]
		disabled: DF.Check
		fixed_duration: DF.Check
		minimum_duration: DF.Int
		no_automatic_payment: DF.Check
		one_time_billing_item: DF.Link | None
		print_format: DF.Link | None
		prior_notice: DF.Int
		recurring_billing_item: DF.Link
		resources: DF.Table[BookingContractResources]
	# end: auto-generated types

	def validate(self):
		# A contract duration only makes sense for fixed-term contracts. Clearing it when the
		# type is switched to open-ended prevents a stale value from silently giving every new
		# contract an end date (the field is only hidden, not reset, when fixed_duration is off).
		if not self.fixed_duration:
			self.contract_duration = 0

		for row in self.deposits:
			if flt(row.amount) <= 0:
				frappe.throw(_("Row {0}: the deposit amount must be greater than 0").format(row.idx))

		if self.contract_template_selector and not self.contract_template:
			template = frappe.db.get_value(
				"Contract Template", self.contract_template_selector, "contract_terms"
			)
			self.contract_template = template

		if self.recurring_billing_item and self.billing_recurrence:
			item_doc = frappe.get_doc("Item", self.recurring_billing_item)
			expected_recurrence = {"recurrence_period": self.billing_recurrence}
			if not item_doc.get("recurrence_periods", expected_recurrence):
				frappe.msgprint(
					_("The recurrence period was enabled automatically for the item {0}").format(
						frappe.bold(self.recurring_billing_item)
					)
				)
				item_doc.append("recurrence_periods", expected_recurrence)
				item_doc.save()

	def get_contract_pricing(self, company, customer):
		recurring_uom = frappe.db.get_value("Recurrence Period", self.billing_recurrence, "billing_interval")
		one_time_uoms = frappe.db.get_value(
			"Item", self.one_time_billing_item, ["stock_uom", "sales_uom"], as_dict=True
		)
		return {
			"recurring_fee": get_item_price(company, self.recurring_billing_item, customer, recurring_uom),
			"one_time_fee": get_item_price(
				company,
				self.one_time_billing_item,
				customer,
				one_time_uoms.get("sales_uom") or one_time_uoms.get("stock_uom"),
			)
			if self.one_time_billing_item
			else 0.0,
		}


def get_item_price(company, item, customer, uom=None):
	customer_doc = frappe.get_doc("Customer", customer)
	price_list = get_default_price_list(customer_doc)
	if not price_list:
		price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")

	args = {
		"company": company,
		"price_list": price_list,
		"currency": frappe.db.get_value("Company", company, "default_currency"),
		"transaction_date": nowdate(),
		"qty": 1,
		"customer": customer,
		"uom": uom,
	}

	price_list_rate = get_price_list_rate_for(args, item)

	args.update(
		{
			"item_code": item,
			"stock_qty": 1,
			"transaction_type": "selling",
			"price_list_rate": price_list_rate,
			"price_list_currency": frappe.db.get_value("Price List", price_list, "currency"),
			"transaction_date": nowdate(),
			"warehouse": frappe.db.get_value("Warehouse", dict(is_group=1, parent_warehouse="")),
		}
	)
	rule = get_pricing_rule_for_item(frappe._dict(args))
	if rule.get("price_list_rate"):
		price_list_rate = rule.get("price_list_rate")

	return price_list_rate or 0
