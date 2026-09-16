frappe.ui.form.on("Subscription", {
	refresh(frm) {
		if (frm.is_new()) return;

		frappe.require("bookings.bundle.js", function () {
			if (!frm.booking_credit_allocation_rules) {
				frm.booking_credit_allocation_rules = new bookings.BookingCreditAllocationRuleTable({
					frm: frm,
					link_field: "subscription",
					start_date_field: "start",
				});
			}
			frm.booking_credit_allocation_rules.refresh();
		});
	},
});
