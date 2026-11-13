frappe.ui.form.on("Company", {
	setup(frm) {
		for (const fieldname of ["booking_deposit_account", "booking_deposit_retention_account"]) {
			frm.set_query(fieldname, () => ({
				filters: {
					is_group: 0,
					company: frm.doc.name,
				},
			}));
		}
	},
});
