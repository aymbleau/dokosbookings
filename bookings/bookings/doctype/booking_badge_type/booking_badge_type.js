// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Badge Type", {
	refresh(frm) {
		// Hide the LMS section if Frappe LMS isn't installed on this site.
		const lms_installed = !!(frappe.boot?.versions || {})["lms"];
		frm.toggle_display("lms_section", lms_installed);

		// Frappe auto-hides read-only Table fields when empty — keep the field
		// non-read-only at the JSON level and disable add/delete at the grid level
		// instead, so the empty grid still renders.
		const grid = frm.fields_dict.granting_events?.grid;
		if (grid) {
			grid.cannot_add_rows = true;
			grid.cannot_delete_rows = true;
			grid.df.read_only = 1;
			grid.refresh();
		}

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
