// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Settings", {
	refresh(frm) {
		frm.set_query('security_deposit_item', function() {
			return {
				filters: {
					"is_deposit": 1,
					"disabled": 0
				}
			};
		});
	},
});
