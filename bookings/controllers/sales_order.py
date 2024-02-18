import frappe
from frappe import _
from frappe.utils import nowdate, add_months, add_days

from webshop.controllers.sales_order import WebshopSalesOrder

class BookingSalesOrder(WebshopSalesOrder):
	def validate_subscription_creation(self):
		if self.booking_contract:
			return

		items = [item.item_code for item in self.items]
		contract_types = [ct for ct in frappe.get_all("Booking Contract Type",
			filters={"disabled": 0, "recurring_billing_item": ("in", items)},
			fields=["name", "recurring_billing_item"]
		)]
		if not contract_types:
			return

		return self.make_contract(contract_types[0])


	def make_contract(self, contract_type):
		contract_type_doc = frappe.get_doc("Booking Contract Type", contract_type.name)

		contract = frappe.new_doc("Booking Contract")
		contract.customer = self.customer
		contract.contract_type = contract_type.name
		contract.contract_start_date = nowdate()
		if contract_type_doc.fixed_contract:
			contract.fixed_duration = contract_type_doc.fixed_contract
			contract.contract_end_date = add_days(add_months(contract.contract_start_date, contract_type_doc.contract_duration), -1)
		else:
			contract.minimum_duration = contract_type_doc.minimum_duration
			contract.prior_notice = contract_type_doc.prior_notice

		for item in self.items:
			if item.item_code == contract_type.recurring_billing_item:
				contract.recurring_rate = item.rate
				break

		for resource in contract_type_doc.resources:
			contract.append("resources", {
				"booking_resource": resource.booking_resource
			})

		quotations = {item.prevdoc_docname for item in self.items}
		quotations_are_signed = frappe.get_all("Quotation", filters={"name": ("in", list(quotations))}, fields=["booking_contract_accepted_user", "booking_contract_accepted_datetime"])
		signatories = list(set(q.booking_contract_accepted_user for q in quotations_are_signed))

		if len(signatories) == 1 and signatories[0] is not None:
			contract.signatory = signatories[0]
			contract.signature_datetime = quotations_are_signed[0].booking_contract_accepted_datetime

		contract.flags.ignore_permissions = True
		contract.insert()
		contract.submit()
		self.db_set("booking_contract", contract.name)

	def get_redirect_url(self, shopping_cart_settings, payment_link = False):
		webform_route = frappe.db.get_value("Web Form", dict(published=1, doc_type="Booking Contract"), "route")
		if not payment_link and self.booking_contract and webform_route:
			if not frappe.db.get_value("Booking Contract", self.booking_contract, "status") == "Active":
				return f"/{webform_route}/{self.booking_contract}/edit"

		return super(BookingSalesOrder, self).get_redirect_url(shopping_cart_settings)

	def set_status(self, update=False, status=None, update_modified=True):
		super(BookingSalesOrder, self).set_status(update, status, update_modified)

		if self.advance_paid == self.grand_total and self.booking_deposit:
			bd_status = frappe.db.get_value("Booking Deposit", self.booking_deposit, "status")
			if bd_status != "Refunded":
				frappe.db.set_value("Booking Deposit", self.booking_deposit, "status", "Paid")


def on_transaction_validation(doc, method):
	if doc.booking_deposit:
		if booking_deposit_account := frappe.db.get_value("Company", doc.company, "booking_deposit_account"):
			if not [row for row in doc.taxes if row.account_head == booking_deposit_account]:
				doc.append("taxes", {
					"charge_type": "Actual",
					"account_head": booking_deposit_account,
					"description": _("Booking Deposit"),
					"tax_amount": frappe.db.get_value("Booking Deposit", doc.booking_deposit, "amount")
				})

			else:
				for row in doc.taxes:
					if row.account_head == booking_deposit_account:
						row.tax_amount = frappe.db.get_value("Booking Deposit", doc.booking_deposit, "amount")

			doc.run_method("calculate_taxes_and_totals")