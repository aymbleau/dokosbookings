// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Badge Type", {
	refresh(frm) {
		// Hide the LMS section if Frappe LMS isn't installed on this site.
		const lms_installed = (frappe.boot?.installed_apps || []).includes("lms");
		frm.toggle_display("lms_section", lms_installed);
		frm.toggle_display("lms_course", lms_installed);

		if (!frm.doc.__islocal) {
			frm.add_custom_button(__("Create granting event"), () => {
				frappe.new_doc("Event", {
					grants_badge_type: frm.doc.name,
					event_type: "Public",
					published: 1,
					allow_registrations: 1,
				});
			});
		}
	},
});
