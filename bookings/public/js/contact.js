// Contracts and subscriptions copy the contact's email when they are made: offer to follow a change
frappe.ui.form.on("Contact", {
	after_save(frm) {
		frm.trigger("propose_email_update");
	},

	async propose_email_update(frm) {
		const method = "bookings.controllers.contact";
		const documents = await frappe.xcall(`${method}.get_documents_with_outdated_email`, {
			contact: frm.doc.name,
		});
		if (!documents?.length) {
			return;
		}

		const escape = frappe.utils.escape_html;
		const items = documents
			.map((d) => `<li>${__(d.doctype)} ${frappe.utils.get_form_link(d.doctype, d.name, true)}: ${escape(d.email || "-")}</li>`)
			.join("");
		frappe.confirm(
			`<p>${__("These open documents still use another email address. Update them to {0}?", [
				`<strong>${escape(frm.doc.email_id)}</strong>`,
			])}</p><ul>${items}</ul>`,
			async () => {
				const updated = await frappe.xcall(`${method}.update_contact_email`, { contact: frm.doc.name });
				frappe.show_alert({
					message: __("Email updated on {0} documents", [updated.length]),
					indicator: "green",
				});
			}
		);
	},
});
