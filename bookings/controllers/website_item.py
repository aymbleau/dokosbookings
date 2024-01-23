import frappe

from webshop.webshop.doctype.website_item.website_item import WebsiteItem

from erpnext.controllers.website_list_for_contact import get_customers_suppliers

class BookingWebsiteItem(WebsiteItem):
	def get_context(self, context):
		super(BookingWebsiteItem, self).get_context(context)

		if context.skip_cart:
			return

		customers, _ = get_customers_suppliers("Booking Contract", frappe.session.user)

		if not (resource := frappe.db.get_value("Booking Resource", dict(website_item=self.name))):
			return

		contract = frappe.qb.DocType("Booking Contract")
		contract_resources = frappe.qb.DocType("Booking Contract Resources")
		query = (
			frappe.qb.from_(contract)
			.join(contract_resources)
			.on(contract.name == contract_resources.parent)
			.select(contract.name)
			.where(contract_resources.booking_resource == resource)
		)

		if customers and isinstance(customers, list):
			query = query.where(contract.customer.isin(customers))

		has_contracts = query.run(as_dict=True)
		if has_contracts:
			context.skip_cart = True