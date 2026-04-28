// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Badge Type", {
	refresh(frm) {
		// Hide the LMS section if Frappe LMS isn't installed on this site.
		const lms_installed = !!(frappe.boot?.versions || {})["lms"];
		frm.toggle_display("lms_section", lms_installed);

		// Frappe hides read-only Table fields when empty — force the events grid to
		// render so admins always see the section (and the create-event button below).
		frm.toggle_display("events_section", true);
		frm.toggle_display("granting_events", true);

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
