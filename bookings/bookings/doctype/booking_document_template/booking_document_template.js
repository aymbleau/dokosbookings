// Copyright (c) 2025, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Document Template", {
	refresh(frm) {
		if (frm.doc.rrule) {
			new frappe.CalendarRecurrence({ frm: frm, show: false });
		}
	},

	select_rrule(frm) {
		new frappe.CalendarRecurrence({ frm: frm, max_date: false, dialog_title: __("When should the document be submitted again ?"), show: true });
		frm.dirty();
	},

	this_document_should_be_submitted_again_periodically(frm) {
		if (!frm.doc.this_document_should_be_submitted_again_periodically) {
			frm.set_value("rrule", null);
			$(frm.fields_dict["repeat"].wrapper).html("");
			frm.refresh_fields("repeat");
		}
	}
});
