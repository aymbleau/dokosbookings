import frappe

from webshop.controllers.sales_order import WebshopSalesOrder

class BookingSalesOrder(WebshopSalesOrder):
	def validate_subscription_creation(self):
		if self.booking_contract:
			return

		items = [item.item_code for item in self.items]
		contract_types = [ct for ct in frappe.get_all("Booking Contract Type", filters={"disabled": 0, "recurring_billing_item": ("in", items)}, fields=["name", "recurring_billing_item"])]
		if not contract_types:
			return

		return self.make_contract(contract_types[0])


	def make_contract(self, contract_type):
		contract_type_doc = frappe.get_doc("Booking Contract Type", contract_type)

		contract = frappe.new_doc("Booking Contract")
		contract.customer = self.customer
		contract.contract_type = contract_type.name
		for item in self.items:
			if item.item_code == contract_type.recurring_billing_item:
				contract.recurring_rate = item.rate
				break

		for resource in contract_type_doc.resources:
			contract.append("resources", {
				"booking_resource": resource.booking_resource
			})

		contract.flags.ignore_permissions = True
		contract.insert()
		self.db_set("booking_contract", contract.name)

	def get_redirect_url(self, shopping_cart_settings, payment_link = False):
		if not payment_link and self.booking_contract and (webform_route := frappe.db.get_value("Web Form", dict(published=1, doc_type="Booking Contract"), "route")):
			return f"/{webform_route}/{self.booking_contract}/edit"

		return super(BookingSalesOrder, self).get_redirect_url(shopping_cart_settings)