// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Deposit", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.status != "Refunded") {
			frm.page.add_action_item(__("Refund"),
				() => frm.trigger("trigger_refund"),
				"es-line-add",
				"btn-secondary"
			);
		}
	},

	trigger_refund(frm) {
		frappe.prompt({
			fieldtype: 'Link',
			label: __('Mode of Payment'),
			fieldname: 'mode_of_payment',
			options: "Mode of Payment",
			reqd: 1,
		}, data => {
			frm.call({
				method: "trigger_refund",
				doc: frm.doc,
				args: {
					mode_of_payment: data.mode_of_payment
				}
			}).then(r => {
				frm.reload_doc()
			})
		});
	}
});
