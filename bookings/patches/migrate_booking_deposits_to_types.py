import frappe
from frappe import _
from frappe.utils import flt

from bookings.bookings.doctype.booking_deposit.booking_deposit import mark_deposits_paid


def execute():
	migrate_legacy_deposits()
	for doctype in ("Sales Order", "Sales Invoice"):
		frappe.delete_doc_if_exists("Custom Field", f"{doctype}-booking_deposit")


def migrate_legacy_deposits():
	contract_type_amounts = get_legacy_deposit_amounts("Booking Contract Type")
	contract_amounts = get_legacy_deposit_amounts("Booking Contract")
	untyped_deposits = frappe.get_all(
		"Booking Deposit", filters={"deposit_type": ("is", "not set")}, pluck="name"
	)
	if not (contract_type_amounts or contract_amounts or untyped_deposits):
		return

	deposit_type = get_default_deposit_type()

	for contract_type in contract_type_amounts:
		if not frappe.db.exists("Booking Contract Deposit", {"parent": contract_type.name}):
			frappe.get_doc(
				{
					"doctype": "Booking Contract Deposit",
					"parent": contract_type.name,
					"parenttype": "Booking Contract Type",
					"parentfield": "deposits",
					"idx": 1,
					"deposit_type": deposit_type,
					"amount": contract_type.deposit,
				}
			).db_insert()

	for contract in contract_amounts:
		create_unsigned_contract_deposit(contract, deposit_type)

	sales_order_by_deposit = get_legacy_sales_order_links()
	for deposit in untyped_deposits:
		frappe.db.set_value(
			"Booking Deposit",
			deposit,
			{"deposit_type": deposit_type, "sales_order": sales_order_by_deposit.get(deposit)},
			update_modified=False,
		)

	linked_orders = {sales_order_by_deposit.get(deposit) for deposit in untyped_deposits} - {None}
	mark_deposits_paid(get_settled_orders(linked_orders))


def get_settled_orders(sales_orders):
	# The former sync missed some payments, and a deposit charged on an order can't be paid by hand
	if not sales_orders:
		return set()

	invoice = frappe.qb.DocType("Sales Invoice")
	item = frappe.qb.DocType("Sales Invoice Item")
	settled = set(
		frappe.qb.from_(item)
		.join(invoice)
		.on(item.parent == invoice.name)
		.select(item.sales_order)
		.where(item.sales_order.isin(list(sales_orders)) & (invoice.status == "Paid"))
		.run(pluck=True)
	)

	for order in frappe.get_all(
		"Sales Order",
		filters={"name": ("in", list(sales_orders)), "docstatus": 1},
		fields=["name", "advance_paid", "rounded_total", "grand_total"],
	):
		if flt(order.advance_paid) > 0 and flt(order.advance_paid) >= flt(
			order.rounded_total or order.grand_total
		):
			settled.add(order.name)

	return settled


def create_unsigned_contract_deposit(contract, deposit_type):
	# A signed contract got its deposit at signature; an unsigned one is charged on its first order
	if frappe.db.exists("Booking Deposit", {"booking_contract": contract.name}) or frappe.db.exists(
		"Sales Order", {"booking_contract": contract.name, "docstatus": 1}
	):
		return

	values = frappe.db.get_value(
		"Booking Contract", contract.name, ["company", "customer", "contract_start_date"], as_dict=True
	)
	deposit = frappe.get_doc(
		{
			"doctype": "Booking Deposit",
			"company": values.company,
			"customer": values.customer,
			"booking_contract": contract.name,
			"deposit_type": deposit_type,
			"amount": contract.deposit,
			"posting_date": values.contract_start_date,
		}
	)
	# The amount is already in a submitted contract's text, which the draft guard protects
	deposit.flags.ignore_validate = True
	deposit.insert(ignore_permissions=True)


def get_legacy_deposit_amounts(doctype):
	# The single `deposit` field is gone from the meta, but its column stays in the table
	if not frappe.db.has_column(doctype, "deposit"):
		return []

	table = frappe.qb.DocType(doctype)
	query = frappe.qb.from_(table).select(table.name, table.docstatus, table.deposit).where(table.deposit > 0)
	if doctype == "Booking Contract":
		# Amendments never charged a deposit, see #188
		query = query.where(table.amended_contract.isnull() | (table.amended_contract == "")).where(
			table.docstatus < 2
		)

	return query.run(as_dict=True)


def get_legacy_sales_order_links():
	if not frappe.db.has_column("Sales Order", "booking_deposit"):
		return {}

	sales_order = frappe.qb.DocType("Sales Order")
	links = (
		frappe.qb.from_(sales_order)
		.select(sales_order.name, sales_order.booking_deposit)
		.where(sales_order.booking_deposit.isnotnull() & sales_order.docstatus.isin([1, 2]))
		# A submitted order wins over a cancelled one that held the same deposit
		.orderby(sales_order.docstatus, order=frappe.qb.desc)
		.run(as_dict=True)
	)
	return {link.booking_deposit: link.name for link in links}


def get_default_deposit_type():
	name = _("Security Deposit", lang=frappe.db.get_single_value("System Settings", "language") or "en")
	if not frappe.db.exists("Booking Deposit Type", name):
		frappe.get_doc({"doctype": "Booking Deposit Type", "deposit_type": name}).insert(
			ignore_permissions=True
		)

	return name
