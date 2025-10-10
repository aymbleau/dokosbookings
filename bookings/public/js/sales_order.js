frappe.provide("bookings.ui");

frappe.ui.form.on("Sales Order", {
	setup(frm) {
		let item_booking_field = frm.get_docfield("items", "resource_booking");
		if (item_booking_field) {
			item_booking_field.get_route_options_for_new_doc = function (row) {
				return {
					item: row.doc.item_code,
					starts_on: row.doc.delivery_date,
					ends_on: row.doc.delivery_date,
				};
			};
		}
	},
	refresh(frm) {
		frappe.require('bookings.bundle.js', function() {
			bookings.ui.display_booking_details(frm)
		})
	}
})