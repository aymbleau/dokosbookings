frappe.ui.form.on("Item", {
	refresh(frm) {
		if (frm.doc.is_deposit) {
			frm.fields_dict["item_defaults"].grid.get_field("income_account").get_query = function(doc, cdt, cdn) {
				const row = locals[cdt][cdn];
				return {
					filters: {
						company: row.company
					}
				}
			}
		}
	}
})