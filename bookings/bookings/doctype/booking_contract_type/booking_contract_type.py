# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from erpnext.accounts.doctype.pricing_rule.pricing_rule import get_pricing_rule_for_item
from erpnext.accounts.party import get_default_price_list
from erpnext.stock.get_item_details import get_price_list_rate_for
from frappe.model.document import Document
from frappe.utils import nowdate


class BookingContractType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_contract_resources.booking_contract_resources import (
			BookingContractResources,
		)

		billing_recurrence: DF.Link
		contract_template: DF.TextEditor | None
		contract_type: DF.Data
		disabled: DF.Check
		one_time_billing_item: DF.Link | None
		recurring_billing_item: DF.Link
		resources: DF.Table[BookingContractResources]
	# end: auto-generated types

	def validate(self):
		if self.recurring_billing_item and self.billing_recurrence:
			item_doc = frappe.get_doc("Item", self.recurring_billing_item)
			expected_recurrence = {"recurrence_period": self.billing_recurrence}
			if not item_doc.get("recurrence_periods", expected_recurrence):
				frappe.msgprint(
					"La période de récurrence a été activée automatiquement pour l'Article {0}".format(
						repr(self.recurring_billing_item)
					)
				)
				item_doc.append("recurrence_periods", expected_recurrence)
				item_doc.save()

	def get_contract_pricing(self, company, customer):
		return {
			"recurring_fee": self.get_item_price(company, self.recurring_billing_item, customer),
			"on_time_fee": self.get_item_price(company, self.one_time_billing_item, customer),
		}

	def get_item_price(self, company, item, customer):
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
			"uom": frappe.db.get_value("Recurrence Period", self.billing_recurrence, "billing_interval"),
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
