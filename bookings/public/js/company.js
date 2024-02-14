frappe.ui.form.on("Company", {
	setup(frm) {
		frm.set_query("booking_deposit_account", function() {
			return {
				filters: {
					"is_group": 0,
					"company": frm.doc.name
				}
			}
		});
	}
})