import frappe
from frappe.utils import strip_html
from frappe.utils.nestedset import get_root_of

from erpnext.utilities.product import get_price
from erpnext.stock.doctype.item.item import get_item_defaults

@frappe.whitelist()
def get_deposit_types(doc):
	doc = frappe._dict(
		frappe.parse_json(doc)
	)

	items = frappe.get_list("Item", filters={"is_deposit": 1, "disabled": 0}, fields=["name", "item_name", "description", "image"])

	party = {}
	if doc.doctype == "Quotation" and doc.party:
		party = frappe.get_cached_doc(doc.party_type, doc.party)
	elif doc.customer:
		party = frappe.get_cached_doc("Customer", doc.customer)

	for item in items:
		defaults = get_item_defaults(item.name, doc.company)
		item["account"] = defaults.income_account
		item["rate"] = get_price(
			item.name,
			doc.get("selling_price_list"),
			party.get("customer_group") or get_root_of("Customer Group"),
			doc.get("company"),
			1,
			party=party
		) or {}

		item["description"] = strip_html(item.description)

	return items