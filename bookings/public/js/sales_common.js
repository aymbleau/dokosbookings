frappe.provide("bookings.ui");

bookings.ui.display_booking_details = (frm) => {
	frm.doc.items.map((item) => {
		if (item.resource_booking) {
			frappe.model.with_doc("Item Booking", item.resource_booking, () => {
				const doc = frappe.get_doc("Item Booking", item.resource_booking);
				frm.add_custom_button(
					__("{0} {1} ({2})", [
						doc.booking_resource,
						frappe.datetime.obj_to_user(doc.starts_on),
						doc.name,
					]),
					() => {
						frappe.set_route("Form", "Item Booking", doc.name);
					},
					__("Linked Bookings")
				);
			});
		}
	});
}