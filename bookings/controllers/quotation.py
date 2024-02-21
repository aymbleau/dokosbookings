import frappe

from bookings.bookings.doctype.booking_deposit.booking_deposit import add_deposit_to_transaction

def on_quotation_validation(doc, method):
	items = [item.item_code for item in doc.items]
	contract_types = [ct for ct in frappe.get_all("Booking Contract Type",
		filters={"disabled": 0, "recurring_billing_item": ("in", items)},
		fields=["name", "recurring_billing_item"]
	)]
	if not contract_types:
		return

	return add_contract_fees(doc, contract_types[0])


def add_contract_fees(quotation, contract_type):
	contract_type_doc = frappe.get_doc("Booking Contract Type", contract_type)

	if contract_type_doc.one_time_billing_item and not any(item for item in quotation.items if item.item_code == contract_type_doc.one_time_billing_item):
		quotation.append("items", {
			"qty": 1,
			"item_code": contract_type_doc.one_time_billing_item
		})

	if contract_type_doc.deposit:
		add_deposit_to_transaction(quotation)