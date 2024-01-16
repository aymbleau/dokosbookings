// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Contract", {
	setup(frm) {
		frappe.dynamic_link = {doc: frm.doc, fieldname: 'customer', doctype: 'Customer'}
		frm.set_query('contact_person', erpnext.queries.contact_query)
	},

	refresh(frm) {
		if (!frm.is_new()) {
			frm.page.set_primary_action(__('Send to customer'), () => {
				frappe.call({
					method: "send_to_customer",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract sent to customer"),
							indicator: "green"
						})
						frm.reload()
					}
				})
			});
		}

		if (frm.doc.contract_type) {
			frm.trigger("set_on_time_fees")
		}
	},

	contract_type(frm) {
		if (frm.doc.contract_type) {
			frm.trigger("set_on_time_fees")
		}
	},

	set_on_time_fees(frm) {
		frappe.db.get_value("Booking Contract Type", frm.doc.contract_type, "one_time_billing_item", r => {
			if (r && r.one_time_billing_item) {
				frm.toggle_display("one_time_fees", true);
			} else {
				frm.toggle_display("one_time_fees", false);
			}
		})
	}
});
