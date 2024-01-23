// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Contract Type", {
	refresh(frm) {
		frappe.require('bookings.bundle.js', function() {
			if (!frm.resources_editor) {
				const resources_area = $(frm.fields_dict.resources_html.wrapper);
				const has_write_permission = frappe.model.can_write(frm.doctype, frm.doc.name);
				frm.resources_editor = new bookings.ResourcesEditor(resources_area, frm, !has_write_permission);
			}
			frm.resources_editor.show();
		})
	},
});
