frappe.provide("bookings.ui");

frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		frappe.require('bookings.bundle.js', function() {
			bookings.ui.display_booking_details(frm)
		})
	}
})