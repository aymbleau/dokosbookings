frappe.ui.form.on("Item", {
	refresh(frm) {
		if (frm.doc.enable_item_booking) {
			frappe.db.get_value("Booking Resource", {"item": frm.doc.name}, "name", (r) => {
				if (r && r.name) {
					frm.set_df_property("description", "read_only", 1);
					const link = frappe.utils.get_form_link("Booking Resource", r.name, true)
					frm.set_df_property("description", "description", `${__("You can edit this description in the booking resource linked to this item")}: ${link}`);
				}
			})
		}
	}
})