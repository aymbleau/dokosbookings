import frappe
from erpnext.selling.doctype.sales_order.sales_order import SalesOrder
from frappe import _
from frappe.utils import add_days, add_months, cint, flt, getdate, squoted

from bookings.bookings.doctype.booking_deposit.booking_deposit import add_deposit_to_transaction


class BookingSalesOrder(SalesOrder):
	def validate_subscription_creation(self):
		if self.booking_contract:
			return

		items = [item.item_code for item in self.items]
		contract_types = [
			ct
			for ct in frappe.get_all(
				"Booking Contract Type",
				filters={"disabled": 0, "recurring_billing_item": ("in", items)},
				fields=["name", "recurring_billing_item"],
			)
		]
		if not contract_types:
			return

		return self.make_contract(contract_types[0])

	def make_contract(self, contract_type):
		contract_type_doc = frappe.get_doc("Booking Contract Type", contract_type.name)

		contract = frappe.new_doc("Booking Contract")
		contract.customer = self.customer
		contract.company = self.company
		contract.customer_address = self.customer_address
		contract.contract_type = contract_type.name
		contract.contract_start_date = frappe.get_doc(
			"Recurrence Period", self.recurrence_period
		).get_start_date(self.from_date)
		if contract_type_doc.fixed_duration:
			contract.fixed_duration = contract_type_doc.fixed_duration
			contract.contract_end_date = add_days(
				add_months(contract.contract_start_date, contract_type_doc.contract_duration), -1
			)
		else:
			contract.minimum_duration = contract_type_doc.minimum_duration
			contract.prior_notice = contract_type_doc.prior_notice

		for item in self.items:
			if item.item_code == contract_type.recurring_billing_item:
				contract.recurring_rate = item.rate
				break

		# The deposit row came over from the quotation; the contract must record that amount to hold it
		deposit_account = frappe.db.get_value("Company", self.company, "booking_deposit_account")
		charged_deposit = sum(tax.tax_amount for tax in self.taxes if tax.account_head == deposit_account)
		contract.deposit = charged_deposit

		for resource in contract_type_doc.resources:
			contract.append("resources", {"booking_resource": resource.booking_resource})

		quotations = {item.prevdoc_docname for item in self.items}
		quotations_are_signed = frappe.get_all(
			"Quotation",
			filters={"name": ("in", list(quotations))},
			fields=["booking_contract_accepted_user", "booking_contract_accepted_datetime"],
		)
		signatories = list(set(q.booking_contract_accepted_user for q in quotations_are_signed))

		if len(signatories) == 1 and signatories[0] is not None:
			contract.signatory = signatories[0]
			contract.signature_datetime = quotations_are_signed[0].booking_contract_accepted_datetime

		contract.flags.ignore_permissions = True
		contract.insert()
		contract.submit()
		self.db_set("booking_contract", contract.name)
		# Check the charged amount: insert() refills a contract with no recurring rate from its type, deposit included
		if charged_deposit and not self.booking_deposit:
			self.db_set("booking_deposit", contract.create_deposit())

	def get_redirect_url(self, shopping_cart_settings, payment_link=False):
		if (
			not payment_link
			and self.booking_contract
			and not frappe.db.get_value("Booking Contract", self.booking_contract, "status") == "Active"
		):
			return f"/bookings-ui/contract/{squoted(self.booking_contract)}"

		if not (
			shopping_cart_settings.authorized_modes_of_payment
			and not shopping_cart_settings.no_payment_gateway
			and (flt(self.rounded_total or self.grand_total) - flt(self.advance_paid)) > 0.0
		):
			return (
				"/bookings-ui/orders"
				if frappe.db.get_single_value("Booking Settings", "orders_enabled")
				else "/bookings-ui"
			)

		# Payment-gateway redirect (ported from the former webshop Sales Order override):
		# reuse an existing submitted Payment Request or create a new one.
		from erpnext.accounts.doctype.payment_request.payment_request import make_payment_request

		if existing_pr := frappe.db.exists(
			"Payment Request",
			dict(reference_doctype=self.doctype, reference_name=self.name, docstatus=1),
		):
			return frappe.db.get_value("Payment Request", existing_pr, "payment_url")

		pr = make_payment_request(
			dn=self.name,
			dt=self.doctype,
			submit_doc=1,
			order_type="Shopping Cart",
			return_doc=1,
		)
		return pr.payment_url

	def set_status(self, update=False, status=None, update_modified=True):
		super().set_status(update, status, update_modified)

		if self.advance_paid == self.grand_total and self.booking_deposit:
			bd_status = frappe.db.get_value("Booking Deposit", self.booking_deposit, "status")
			if bd_status != "Refunded":
				frappe.db.set_value("Booking Deposit", self.booking_deposit, "status", "Paid")

	def on_cancel(self):
		super().on_cancel()
		item_bookings = [item.resource_booking for item in self.items if item.resource_booking]
		if item_bookings:
			frappe.msgprint(
				_("Would you like to cancel the associated resource bookings ?"),
				primary_action={
					"server_action": "bookings.controllers.sales_order.cancel_item_bookings",
					"args": {
						"names": item_bookings,
					},
					"hide_on_success": True,
					"label": _("Cancel bookings"),
				},
			)

	def validate_delivery_date(self):
		self.set_skip_delivery_note()
		self.set_delivery_date_for_item_bookings
		super().validate_delivery_date()

	def set_delivery_date_for_item_bookings(self):
		for d in self.get("items"):
			if d.get("resource_booking") and not d.get("delivery_date"):
				d.delivery_date = getdate(
					frappe.db.get_value("Resource Booking", d.get("resource_booking"), "starts_on")
				)

	def set_total_advance_paid(self):
		super().set_total_advance_paid()
		self.update_item_bookings()

	def on_submit(self):
		self.update_item_bookings()
		super().on_submit()

	def update_item_bookings(self):
		order_type = "portal" if self.order_type == "Shopping Cart" else "desk"
		confirmation_mode = frappe.db.get_single_value(
			"Booking Settings", f"{order_type}_booking_confirmation_mode"
		)

		advance_paid = flt(frappe.db.get_value(self.doctype, self.name, "advance_paid"))
		# Compare the advance against rounded_total: with a multi-decimal currency the cash
		# advance is rounded, so matching raw grand_total would miss by the rounding remainder.
		paid_in_full = advance_paid >= flt(self.rounded_total or self.grand_total)

		for d in self.get("items"):
			if d.get("resource_booking"):
				# Confirm up front when the order is fully paid, regardless of the mode
				if confirmation_mode == "On Order" or paid_in_full:
					status = "Confirmed"
				elif confirmation_mode == "On Payment":
					t1 = frappe.qb.DocType("Sales Invoice")
					t2 = frappe.qb.DocType("Sales Invoice Item")
					linked_si = (
						frappe.qb.from_(t1)
						.join(t2)
						.on(t1.name == t2.parent)
						.select(t1.status)
						.where((t2.so_detail == d.name) & (t1.docstatus == 1))
						.run()
					)
					# Check if there is any unpaid sales invoice for this sales order
					if linked_si and not any([x for x in linked_si if x[0] != "Paid"]):
						status = "Confirmed"
					else:
						status = "Not confirmed"
				else:
					# Mode "Never" or any other value
					status = "Not confirmed"

				if frappe.db.get_value("Resource Booking", d.resource_booking, "deduct_booking_credits"):
					# Check directly in booking in case the pricing rule is only associated with the quotation
					status = "Confirmed"

				frappe.db.set_value("Resource Booking", d.resource_booking, "status", status)

	def set_skip_delivery_note(self):
		if self.order_type == "Shopping Cart" and not self.skip_delivery_note:
			if all(d.resource_booking for d in self.items):
				self.skip_delivery_note = 1


def on_transaction_validation(doc, method):
	if doc.booking_deposit:
		add_deposit_to_transaction(doc)


@frappe.whitelist()
def cancel_item_bookings(names: str, *args, **kwargs):
	for booking in frappe.parse_json(names):
		if frappe.has_permission("Resource Booking", ptype="write", doc=booking):
			frappe.db.set_value("Resource Booking", booking, "status", "Cancelled")
