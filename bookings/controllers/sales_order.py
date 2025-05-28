import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, squoted
from webshop.controllers.sales_order import WebshopSalesOrder

from bookings.bookings.doctype.booking_deposit.booking_deposit import add_deposit_to_transaction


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
		contract.customer_address = self.customer_address
		contract.contract_type = contract_type.name
		contract.contract_start_date = frappe.get_doc(
			"Recurrence Period", self.recurrence_period
		).get_start_date(self.from_date)
		if contract_type_doc.fixed_duration:
			contract.fixed_duration = contract_type_doc.fixed_duration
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
		redirect_old_pages_to_new_portal = frappe.db.get_single_value("Booking Settings", "redirect_old_pages_to_new_portal")
		if not payment_link and self.booking_contract and webform_route:
			if not frappe.db.get_value("Booking Contract", self.booking_contract, "status") == "Active":
				if redirect_old_pages_to_new_portal:
					return f"/bookings-ui/contract/{squoted(self.booking_contract)}"
				else:
					return f"/{webform_route}/{self.booking_contract}/edit"

		if redirect_old_pages_to_new_portal and not (
			shopping_cart_settings.authorized_modes_of_payment
			and not shopping_cart_settings.no_payment_gateway
			and (flt(self.rounded_total or self.grand_total) - flt(self.advance_paid))
			> 0.0
		):
			return "/bookings-ui/orders"

		return super().get_redirect_url(shopping_cart_settings)

	def set_status(self, update=False, status=None, update_modified=True):
		super().set_status(update, status, update_modified)

		if self.advance_paid == self.grand_total and self.booking_deposit:
			bd_status = frappe.db.get_value("Booking Deposit", self.booking_deposit, "status")
			if bd_status != "Refunded":
				frappe.db.set_value("Booking Deposit", self.booking_deposit, "status", "Paid")

	def on_cancel(self):
		super().on_cancel()
		item_bookings = [item.item_booking for item in self.items if item.item_booking]
		if item_bookings:
			frappe.msgprint(_("Would you like to cancel the associated item bookings ?"),
				primary_action={
					"server_action": "bookings.controllers.sales_order.cancel_item_bookings",
					"args": item_bookings,
					"hide_on_success": True,
					"label": _("Cancel bookings")
				}
			)

	def validate_delivery_date(self):
		self.set_skip_delivery_note()
		self.set_delivery_date_for_item_bookings
		super().validate_delivery_date()

	def set_delivery_date_for_item_bookings(self):
		for d in self.get("items"):
			if d.get("item_booking") and not d.get("delivery_date"):
				d.delivery_date = getdate(
					frappe.db.get_value("Item Booking", d.get("item_booking"), "starts_on")
				)

	def set_total_advance_paid(self):
		super().set_total_advance_paid()
		self.update_item_bookings()

	def on_submit(self):
		self.update_item_bookings()
		super().on_submit()

	def update_item_bookings(self):
		order_type = "portal" if self.order_type=="Shopping Cart" else "desk"
		confirmation_mode = frappe.db.get_single_value(
			"Venue Settings", f"{order_type}_booking_confirmation_mode"
		)

		for d in self.get("items"):
			if d.get("item_booking"):
				# Check if the confirmation should be set before payment or if advance paid equals due amount
				if confirmation_mode == "On Order" or self.grand_total == frappe.db.get_value(
					self.doctype, self.name, "advance_paid"
				):
					status = "Confirmed"
				elif confirmation_mode == "On Payment":
					linked_si = frappe.db.sql(
						"""select t1.status
						from `tabSales Invoice` t1,`tabSales Invoice Item` t2
						where t1.name = t2.parent and t2.so_detail = %s and t1.docstatus = 1""",
						d.name,
					)
					# Check if there is any unpaid sales invoice for this sales order
					if linked_si and not any([x for x in linked_si if x[0] != "Paid"]):
						status = "Confirmed"
					else:
						status = "Not confirmed"
				else:
					# Mode "Never" or any other value
					status = "Not confirmed"

				if frappe.db.get_value("Item Booking", d.item_booking, "deduct_booking_credits"):
					# Check directly in booking in case the pricing rule is only associated with the quotation
					status = "Confirmed"

				frappe.db.set_value("Item Booking", d.item_booking, "status", status)

	def set_skip_delivery_note(self):
		if self.order_type == "Shopping Cart" and not self.skip_delivery_note:
			if all(
				d.item_booking or frappe.get_cached_value("Item", d.item_code, "enable_item_booking")
				for d in self.items
			):
				self.skip_delivery_note = 1


def on_transaction_validation(doc, method):
	if doc.booking_deposit:
		add_deposit_to_transaction(doc)


@frappe.whitelist()
def cancel_item_bookings(args: str):
	for booking in frappe.parse_json(args):
		if frappe.has_permission("Item Booking", ptype="write", doc=booking):
			frappe.db.set_value("Item Booking", booking, "status", "Cancelled")
