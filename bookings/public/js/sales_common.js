frappe.provide("bookings.ui");

// Record Payment and Refund post a journal entry, from the deposit form or the contract's deposit cards
bookings.ui.prompt_deposit_entry = (deposit_name, method, title, on_done) => {
	frappe.prompt(
		[
			{
				fieldtype: "Link",
				label: __("Mode of Payment"),
				fieldname: "mode_of_payment",
				options: "Mode of Payment",
				reqd: 1,
			},
			{
				fieldtype: "Date",
				label: __("Date"),
				fieldname: "posting_date",
				default: frappe.datetime.nowdate(),
				reqd: 1,
			},
		],
		(values) =>
			frappe
				.call({
					method: "run_doc_method",
					args: { dt: "Booking Deposit", dn: deposit_name, method, args: values },
				})
				.then(on_done),
		title
	);
};

// Closing a paid deposit keeps part of it and gives the rest back to the bank or the customer account
bookings.ui.prompt_deposit_close = (deposit_name, amount, on_done) => {
	frappe.prompt(
		[
			{
				fieldtype: "Currency",
				label: __("Retained Amount"),
				fieldname: "retained_amount",
				default: 0,
				description: __("Part of the deposit kept, for a lost key or damage. The deposit is {0}.", [
					format_currency(amount),
				]),
			},
			{
				fieldtype: "Select",
				label: __("Refund the Rest To"),
				fieldname: "refund_to",
				options: [
					{ value: "Bank", label: __("Bank") },
					{ value: "Customer", label: __("Customer Account") },
				],
				default: "Bank",
				description: __("A credit on the customer account settles their unpaid invoices"),
				depends_on: (values) => flt(values.retained_amount) < flt(amount),
			},
			{
				fieldtype: "Link",
				label: __("Mode of Payment"),
				fieldname: "mode_of_payment",
				options: "Mode of Payment",
				depends_on: (values) => flt(values.retained_amount) < flt(amount) && values.refund_to === "Bank",
				mandatory_depends_on: (values) =>
					flt(values.retained_amount) < flt(amount) && values.refund_to === "Bank",
			},
			{
				fieldtype: "Date",
				label: __("Date"),
				fieldname: "posting_date",
				default: frappe.datetime.nowdate(),
				reqd: 1,
			},
		],
		(values) =>
			frappe
				.call({
					method: "run_doc_method",
					args: { dt: "Booking Deposit", dn: deposit_name, method: "close", args: values },
				})
				.then(on_done),
		__("Close Deposit"),
		__("Close")
	);
};
