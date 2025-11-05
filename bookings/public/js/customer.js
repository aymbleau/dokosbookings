
frappe.ui.form.on("Customer", {
	refresh(frm) {
		frm.trigger("booking_credits_dashboard");
	},

	booking_credits_dashboard(frm) {
		return frappe
			.call({
				method: "bookings.bookings.doctype.booking_credit.booking_credit.has_booking_credits",
				args: {
					customer: frm.doc.name,
				},
			})
			.then((r) => {
				if (r.message && !frm.is_new() && !frm.get_balance) {
					frm.get_balance = true;
					return frappe.xcall(
						"bookings.bookings.doctype.booking_credit.booking_credit.get_balance",
						{
							customer: frm.doc.name,
						}
					);
				}
			})
			.then((balance) => {
				if (!balance || !Object.keys(balance).length) {
					return;
				}
				frm.dashboard.add_section(
					frappe.render_template("booking_credit_dashboard", {
						balance: Object.keys(balance).map((bct) => {
							return { booking_credit_type: bct || "", balance: balance[bct] };
						}),
						customer: frm.doc.customer_name,
						date: frm.doc.date,
						total: Object.values(balance).reduce((a, b) => a + b, 0),
					}),
					__("Booking Credits Balance")
				);
				frm.dashboard.show();
				frm.get_balance = false;
	
				frm.trigger("bind_reconciliation_btns");
			});
	}
})


