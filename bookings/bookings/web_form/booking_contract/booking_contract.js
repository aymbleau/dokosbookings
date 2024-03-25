frappe.init_client_script = () => {
	{%  if contract_status == "Active" %}
	frappe.web_form.after_load = () => {
		const $cancel_button = $(`<button class="btn btn-danger btn-terminate btn-sm ml-2" type="button">
			${__("Terminate")}
		</button>`);
		$cancel_button.insertAfter(".web-form-footer .right-area");

		$(".web-form-footer .btn-terminate").on("click", () => {
			terminate_contract()
		});

		const $termination = $(`<p>${__("This contract can be terminated on the")} {{ termination_date }}</p>`)
		$termination.insertAfter(".web-form-footer .center-area");
	}
	{% elif contract_status == "Pending Signature" %}
		$(".web-form-actions .edit-button").text({{ _("Sign your contract") | json }});
		$(".web-form-actions .edit-button").removeClass("btn-default");
		$(".web-form-actions .edit-button").addClass("btn-primary");
	{% endif %}
}

const terminate_contract = () => {
	frappe.confirm(__("Confirm the termination of your contract"), () => {
		frappe.call({
			method: "bookings.bookings.web_form.booking_contract.booking_contract.terminate_contract",
			args: {
				contract: frappe.web_form.doc.name
			}
		}).then(r => {
			window.location = "/booking-contracts"
		})
	})
}