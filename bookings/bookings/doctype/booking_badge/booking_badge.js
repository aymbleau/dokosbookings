// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Badge", {
	refresh(frm) {
		if (frm.doc.expiration_date && (frm.doc.expiration_date < frappe.datetime.now_date())) {
			frappe.show_alert({
				message: __("The expiration date is in the past"),
				indicator: "orange"
			})
		}
	},
	setup(frm) {
		frm.set_query("user", function() {
			return {
				query: "frappe.core.doctype.user.user.user_query",
				filters: {
					ignore_user_type: 1
				}
			}
		});
	},
});
