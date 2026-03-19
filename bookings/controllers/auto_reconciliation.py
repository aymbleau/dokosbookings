import re

import frappe
from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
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

	existing = frappe.get_all(
		"Booking Contract",
		filters={"name": ("in", list(candidates))},
		pluck="name",
	)
	return set(existing)


def _get_unpaid_invoice_names_for_contracts(contract_names):
	"""Return names of unpaid Sales Invoices for the given Booking Contracts, oldest first."""
	si = frappe.qb.DocType("Sales Invoice")

	return (
		frappe.qb.from_(si)
		.select(si.name)
		.where(si.docstatus == 1)
		.where(si.outstanding_amount > 0)
		.where(si.booking_contract.isin(list(contract_names)))
		.orderby(si.posting_date)
		.orderby(si.name)
		.run(pluck=True)
	)


def _reconcile_invoices(bank_transaction, invoice_names):
	"""Create Payment Entries for invoices and link them to the bank transaction (FIFO)."""
	bt = frappe.get_doc("Bank Transaction", bank_transaction.get("name"))
	gl_account = frappe.get_cached_value("Bank Account", bt.bank_account, "account")
	bt_currency = frappe.get_cached_value("Company", bt.company, "default_currency")
	remaining = flt(bt.unallocated_amount)

	for invoice_name in invoice_names:
		if remaining <= 0:
			break

		outstanding = flt(frappe.db.get_value("Sales Invoice", invoice_name, "outstanding_amount"))
		if outstanding <= 0:
			continue

		# Skip multi-currency invoices — exchange rate handling is out of scope
		invoice_currency = frappe.db.get_value("Sales Invoice", invoice_name, "currency")
		if invoice_currency != bt_currency:
			continue

		allocated = min(remaining, outstanding)

		pe = get_payment_entry("Sales Invoice", invoice_name, bank_account=gl_account)
		pe.paid_amount = allocated
		pe.received_amount = allocated
		pe.reference_no = bt.reference_number or bt.name
		pe.reference_date = getdate(bt.date)

		for ref in pe.references:
			if ref.reference_name == invoice_name:
				ref.allocated_amount = allocated

		pe.flags.ignore_permissions = True
		pe.insert()
		pe.submit()

		bt.append(
			"payment_entries",
			{
				"payment_document": "Payment Entry",
				"payment_entry": pe.name,
				"allocated_amount": allocated,
				"party": frappe.db.get_value("Sales Invoice", invoice_name, "customer"),
				"date": getdate(pe.reference_date),
			},
		)
		remaining -= allocated

	if remaining < flt(bt.unallocated_amount):
		bt.save()
		# Clear cached doc so the erpnext caller sees updated unallocated_amount
		frappe.clear_document_cache("Bank Transaction", bt.name)
