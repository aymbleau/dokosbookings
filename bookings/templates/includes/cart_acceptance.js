window.handle_primary_buttons = () => {
	let checkbox = document.getElementById('cart_acceptance_checkbox_{{ doc.name }}')

	checkbox.addEventListener("change", () => {
		frappe.call({
			method: "bookings.controllers.cart.accept_contract",
			args: {
				quotation: "{{ doc.name }}",
				accepted: checkbox.checked
			}
		}).then(r => {
			shopping_cart._request_callback(r);
		})
	})
}

window.handle_primary_buttons();


if (!window.has_been_executed) {
	document.addEventListener("DOMContentLoaded", () => {
		handle_primary_buttons();
	});
	
	document.addEventListener("cart-update", () => {
		handle_primary_buttons();
	});
}

window.has_been_executed = true;
