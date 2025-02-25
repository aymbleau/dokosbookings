frappe.provide("bookings.ui");

frappe.ui.form.on("Quotation", {
	refresh(frm) {
		frappe.require('bookings.bundle.js', function() {
			bookings.ui.display_booking_details(frm)
		})
	}
})