frappe.ui.form.on("Quotation", {
	setup(frm) {
		const delete_quotation = frm._delete.bind(frm);
		frm._delete = () => {
			const bookings = (frm.doc.items || []).filter((row) => row.resource_booking);
			if (!bookings.length) {
				return delete_quotation();
			}

			frappe.warn(
				__("Confirm"),
				__(
					"Permanently delete {0}? Its {1} linked resource booking(s) will be deleted too.",
					[frappe.utils.escape_html(frm.docname).bold(), bookings.length]
				),
				() =>
					frappe.model.delete_doc(
						frm.doctype,
						frm.docname,
						() => window.history.back(),
						true
					),
				__("Delete")
			);
		};
	},
});
