import re

import frappe
from erpnext.accounts.utils import get_account_currency
from frappe.utils import flt, getdate


def reconcile_booking_contracts(bank_transaction):
	"""Auto-reconciliation hook: match bank transactions to unpaid invoices by Booking Contract name.

	Called by erpnext via the `auto_reconciliation_methods` hook for each bank transaction
	during auto-reconciliation. Searches the transaction's reference_number and description
	for Booking Contract names, then reconciles with unpaid invoices (FIFO, oldest first).
	"""
	if flt(bank_transaction.get("unallocated_amount")) <= 0:
		return

	contract_names = _extract_contract_names(bank_transaction)
	if not contract_names:
		return

	invoice_names = _get_unpaid_invoice_names_for_contracts(contract_names)
	if not invoice_names:
		return

	_reconcile_invoices(bank_transaction, invoice_names)


def _extract_contract_names(bank_transaction):
	"""Find Booking Contract names in bank transaction reference_number and description.

	Scans references using all known Series prefixes (same approach as erpnext's standard
	auto-reconciliation), then confirms matches exist as Booking Contracts.
	"""
	series = frappe.qb.DocType("Series")
	prefixes = [p for p in frappe.qb.from_(series).select(series.name).run(pluck=True) if p]

	candidates = set()
	for prefix in prefixes:
		search_regex = rf"{re.escape(prefix)}[^ ]*"
		for field in ("reference_number", "description"):
			text = bank_transaction.get(field)
			if text:
				candidates.update(re.findall(search_regex, text, re.IGNORECASE))

	if not candidates:
		return set()

	return set(
		frappe.get_all(
			"Booking Contract",
			filters={"name": ("in", candidates)},
			pluck="name",
		)
	)


def _get_unpaid_invoice_names_for_contracts(contract_names):
	"""Return unpaid Sales Invoice data for the given Booking Contracts, oldest first."""
	si = frappe.qb.DocType("Sales Invoice")

	return (
		frappe.qb.from_(si)
		.select(
			si.name,
			si.customer,
			si.currency,
			si.debit_to,
			si.due_date,
			si.outstanding_amount,
			si.rounded_total,
			si.grand_total,
		)
		.where(si.docstatus == 1)
		.where(si.outstanding_amount > 0)
		.where(si.booking_contract.isin(list(contract_names)))
		.orderby(si.posting_date)
		.orderby(si.name)
		.run(as_dict=True)
	)


def _reconcile_invoices(bank_transaction, invoices):
	"""Create a single Payment Entry against matched invoices and link it to the bank transaction.

	Follows the same pattern as erpnext's BankReconciliation.get_payment_entry:
	one PE with multiple reference rows, FIFO allocation.
	"""
	bt_name = bank_transaction.get("name")
	bank_account_name = bank_transaction.get("bank_account")
	bank_account_doc = frappe.get_doc("Bank Account", bank_account_name)
	company = bank_account_doc.company
	bt_currency = frappe.get_cached_value("Company", company, "default_currency")

	# Filter out multi-currency invoices
	invoices = [si for si in invoices if si.currency == bt_currency and flt(si.outstanding_amount) > 0]
	if not invoices:
		return

	# All invoices must share the same customer and receivable account (same as BankReconciliation)
	customers = {si.customer for si in invoices}
	if len(customers) > 1:
		frappe.logger().info(f"Auto-reconciliation skipped for {bt_name}: invoices span multiple customers")
		return

	party_accounts = {si.debit_to for si in invoices}
	if len(party_accounts) > 1:
		frappe.logger().info(
			f"Auto-reconciliation skipped for {bt_name}: invoices span multiple receivable accounts"
		)
		return

	customer = invoices[0].customer
	party_account = invoices[0].debit_to
	party_account_currency = get_account_currency(party_account)
	account_currency = get_account_currency(bank_account_doc.account)

	total_outstanding = sum(flt(si.outstanding_amount) for si in invoices)
	unallocated = flt(bank_transaction.get("unallocated_amount"))
	amount_to_allocate = min(abs(unallocated), total_outstanding)

	if amount_to_allocate <= 0:
		return

	bt_date = bank_transaction.get("date")
	bt_reference_number = bank_transaction.get("reference_number")

	# Build Payment Entry — mirrors BankReconciliation.get_payment_entry
	pe = frappe.new_doc("Payment Entry")
	pe.payment_type = "Receive"
	pe.company = company
	pe.posting_date = getdate(bt_date)
	pe.party_type = "Customer"
	pe.party = customer
	pe.paid_from = party_account
	pe.paid_to = bank_account_doc.account
	pe.paid_from_account_currency = party_account_currency
	pe.paid_to_account_currency = account_currency
	pe.paid_amount = amount_to_allocate
	pe.received_amount = amount_to_allocate
	pe.reference_no = bt_reference_number or bt_name
	pe.reference_date = getdate(bt_date)
	pe.bank_account = bank_account_doc.name

	# Allocate FIFO across invoices
	total_allocated = 0
	for si in invoices:
		remaining = amount_to_allocate - total_allocated
		if remaining <= 0:
			break

		outstanding = flt(si.outstanding_amount)
		allocated = min(outstanding, remaining)

		pe.append(
			"references",
			{
				"reference_doctype": "Sales Invoice",
				"reference_name": si.name,
				"due_date": si.due_date,
				"total_amount": flt(si.rounded_total) or flt(si.grand_total),
				"outstanding_amount": outstanding,
				"allocated_amount": allocated,
			},
		)
		total_allocated += allocated

	pe.setup_party_account_field()
	pe.set_missing_values()
	pe.flags.ignore_permissions = True
	pe.insert()
	pe.submit()

	# Link PE to bank transaction — reload right before saving to avoid
	# "Document has been modified" errors from concurrent changes.
	bt = frappe.get_doc("Bank Transaction", bt_name)
	bt.append(
		"payment_entries",
		{
			"payment_document": "Payment Entry",
			"payment_entry": pe.name,
			"allocated_amount": amount_to_allocate,
			"party": customer,
			"date": getdate(pe.reference_date),
		},
	)
	bt.save()

	# Update the in-memory dict so downstream code sees the reduced unallocated_amount.
	# Also clear description/reference_number to prevent erpnext's standard
	# AutoBankReconciliation from finding overlapping invoice names in the text
	# and attempting a second PE with paid_amount=0.
	_update_bank_transaction_dict(bank_transaction, bt)


def _update_bank_transaction_dict(bank_transaction, bt):
	"""Sync the in-memory bank_transaction with the saved Bank Transaction state."""
	fields = {"unallocated_amount": bt.unallocated_amount}
	if flt(bt.unallocated_amount) <= 0:
		fields["description"] = ""
		fields["reference_number"] = ""

	for key, value in fields.items():
		if isinstance(bank_transaction, dict):
			bank_transaction[key] = value
		else:
			setattr(bank_transaction, key, value)
