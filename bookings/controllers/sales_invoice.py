import frappe

from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice

class BookingSalesInvoice(SalesInvoice):
	def set_status(self, update=False, status=None, update_modified=True):
		super(BookingSalesInvoice, self).set_status(update, status, update_modified)

		if self.status == "Paid" and self.booking_deposit:
			bd_status = frappe.db.get_value("Booking Deposit", self.booking_deposit, "status")
			if bd_status != "Refunded":
				frappe.db.set_value("Booking Deposit", self.booking_deposit, "status", "Paid")