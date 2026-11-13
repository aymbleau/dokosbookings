// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Deposit", {
	onload(frm) {
		// Amend copies no_copy fields, but the cancelled original's order, entry and status aren't the
		// amendment's: left in, the save fails on a link to a cancelled document. Frappe checks links
		// before any server hook runs, so this can't move to the controller.
		if (frm.is_new() && frm.doc.amended_from) {
			frm.doc.sales_order = null;
			frm.doc.payment_journal_entry = null;
			frm.doc.status = "Draft";
		}
	},

	refresh(frm) {
		frm.page.clear_actions_menu();
		if (frm.doc.docstatus != 1) {
			return;
		}

		const can_post_entry = frappe.model.can_submit("Journal Entry");
		if (frm.doc.status == "Paid" && can_post_entry) {
			frm.page.add_action_item(__("Close"), () =>
				frappe.require("bookings.bundle.js", () =>
					bookings.ui.prompt_deposit_close(frm.doc.name, frm.doc.amount, () => frm.reload_doc())
				)
			);
		}

		// A deposit charged on an order turns paid with its invoice: it has no entry of its own
		if (frm.doc.status == "Requested" && !frm.doc.sales_order && can_post_entry) {
			frm.page.add_action_item(__("Record Payment"),
				() => frm.events.prompt_journal_entry(frm, "record_payment", __("Record Payment")),
			);
		}
	},

	prompt_journal_entry(frm, method, title) {
		frappe.require("bookings.bundle.js", () =>
			bookings.ui.prompt_deposit_entry(frm.doc.name, method, title, () => frm.reload_doc())
		);
	}
});
