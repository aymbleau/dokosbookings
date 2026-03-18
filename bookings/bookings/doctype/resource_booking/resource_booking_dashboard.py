from frappe import _


def get_data():
	return {
		"fieldname": "resource_booking",
		"transactions": [
			{"label": _("Quotations"), "items": ["Quotation"]},
			{"label": _("Sales Orders"), "items": ["Sales Order"]},
			{"label": _("Sales Invoices"), "items": ["Sales Invoice"]},
		],
	}
