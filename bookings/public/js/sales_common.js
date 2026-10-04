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
