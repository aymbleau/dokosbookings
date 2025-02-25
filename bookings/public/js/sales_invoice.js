frappe.provide("bookings.ui");

frappe.ui.form.on("Sales Invoice", {
	refresh(frm) {
		frappe.require('bookings.bundle.js', function() {
			bookings.ui.display_booking_details(frm)
		})
	}
})