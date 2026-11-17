// Copyright (c) 2025, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Document", {
	refresh(frm) {
		frm.trigger("set_validation_indicator");
		frm.trigger("add_validation_buttons");
	},

	set_validation_indicator(frm) {
		if (frm.doc.docstatus !== 1 || frm.doc.validation_status === "Approved") {
			return;
		}
		const colors = { Pending: "orange", Rejected: "red" };
		frm.page.set_indicator(__(frm.doc.validation_status), colors[frm.doc.validation_status]);
	},

	add_validation_buttons(frm) {
		if (frm.doc.docstatus !== 1) {
			return;
		}

		if (frm.doc.validation_status !== "Approved") {
			frm.add_custom_button(
				__("Approve"),
				() => frm.call("approve").then(() => frm.reload_doc()),
				__("Validation"),
			);
		}

		if (frm.doc.validation_status !== "Rejected") {
			frm.add_custom_button(__("Reject"), () => frm.trigger("reject_document"), __("Validation"));
		}
	},

	reject_document(frm) {
		frappe.prompt(
			{
				fieldname: "reason",
				fieldtype: "Small Text",
				label: __("Reason"),
				description: __("The customer sees this reason on the portal"),
				reqd: 1,
			},
			({ reason }) => frm.call("reject", { reason }).then(() => frm.reload_doc()),
			__("Reject the document"),
			__("Reject"),
		);
	},
});
