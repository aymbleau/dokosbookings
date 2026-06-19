import frappe
from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice


class BookingSalesInvoice(SalesInvoice):
	def set_status(self, update=False, status=None, update_modified=True):
		previous_status = self.status
		super().set_status(update, status, update_modified)

		if self.status == "Paid":
			if self.booking_deposit:
				bd_status = frappe.db.get_value("Booking Deposit", self.booking_deposit, "status")
				if bd_status != "Refunded":
					frappe.db.set_value("Booking Deposit", self.booking_deposit, "status", "Paid")

			# Only on the actual transition: set_status runs repeatedly on the payment
			# posting path, and re-confirming on every call would rewrite bookings needlessly.
			if previous_status != "Paid":
				self.confirm_linked_bookings_on_payment()

	def confirm_linked_bookings_on_payment(self):
		"""Trigger the Sales Order's booking-confirmation logic on invoice payment.

		``update_item_bookings`` only runs on SO submit and advance-payment changes, so
		under "On Payment" mode a booking stays "Not confirmed" until its order is
		re-evaluated. A payment is booked against the invoice, not the order, so without
		this the order never re-runs and the now-Paid invoice is never seen.
		"""
		sales_orders = {
			item.sales_order
			for item in self.get("items")
			if item.get("resource_booking") and item.get("sales_order")
		}
		for sales_order in sales_orders:
			# A cancelled or deleted order must not be re-confirmed during payment posting.
			if frappe.db.get_value("Sales Order", sales_order, "docstatus") != 1:
				continue
			frappe.get_doc("Sales Order", sales_order).update_item_bookings()
