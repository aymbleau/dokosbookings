// Copyright (c) 2025, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Neop Integration Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Sync"), () => {
			return frappe.xcall("bookings.bookings.doctype.neop_integration_settings.neop_integration_settings.api.job.sync");
		});
	}
});
