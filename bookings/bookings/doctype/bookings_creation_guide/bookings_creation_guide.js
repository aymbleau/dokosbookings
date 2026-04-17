// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Creation Guide", {
	refresh(frm) {
		frm.add_custom_button(__("Preview in Portal"), () => {
			const slug = frm.doc.slug;
			if (slug) {
				window.open(`/bookings-ui/creation-guides/${slug}`, "_blank");
			} else {
				frappe.msgprint(__("Save the guide first to generate its URL."));
			}
		});

		if (frm.doc.status === "Draft" && !frm.is_new()) {
			frm.add_custom_button(__("Publish"), () => {
				frm.set_value("status", "Published");
				frm.save();
			}, __("Actions"));
		}

		if (frm.doc.status === "Published") {
			frm.add_custom_button(__("Unpublish"), () => {
				frm.set_value("status", "Draft");
				frm.save();
			}, __("Actions"));
		}
	},

	title(frm) {
		if (!frm.doc.slug && frm.doc.title) {
			const slug = frm.doc.title
				.toLowerCase()
				.trim()
				.replace(/[^a-z0-9\s-]/g, "")
				.replace(/\s+/g, "-")
				.replace(/-+/g, "-");
			frm.set_value("slug", slug);
		}
	},
});
