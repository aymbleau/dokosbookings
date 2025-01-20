frappe.init_client_script = () => {
	{%  if contract_status == "Active" %}
	frappe.web_form.after_load = () => {
		const $cancel_button = $(`<button class="btn btn-danger btn-terminate btn-sm ml-2" type="button">
			{{ _("Terminate") |e }}
		</button>`);
		$cancel_button.insertAfter(".web-form-footer .right-area");

		$(".web-form-footer .btn-terminate").on("click", () => {
			terminate_contract()
		});

		const $termination = $(`<p>{{ _("This contract can be terminated on the") |e }} {{ termination_date }}</p>`)
		$termination.insertAfter(".web-form-footer .center-area");

		$(".web-form-title").append(`<div class='text-left'><span class='indicator-pill green'>{{ _(contract_status) }}</span></div>`)
	}
	{% elif contract_status == "Pending Signature" %}
		$(".web-form-actions .edit-button").text({{ _("Sign your contract") | json }});
		$(".web-form-actions .edit-button").removeClass("btn-default");
		$(".web-form-actions .edit-button").addClass("btn-primary");

		$(".web-form-title").append(`<div class='text-left'><span class='indicator-pill yellow'>{{ _(contract_status) }}</span></div>`)
	{% endif %}

	frappe.web_form.validate = () => {
		const values = frappe.web_form.get_values()

		if (values.signature_checkbox == 0 && !values.signature) {
			frappe.msgprint(__("Please check the validation checkbox in order to sign your contract"))
			return false;
		}
	}

	{% if print_url %}
	const iframe = document.createElement("iframe");
	const text = document.body.querySelector('[data-fieldname="contract"]');

	iframe.src = {{ print_url | json }};
	iframe.classList.add("hidden");
	iframe.style.width = "100%";
	iframe.style.height = "100vh";
	iframe.addEventListener("load", () => {
		iframe.classList.remove("hidden");
		text.classList.add("hidden");
	});

	text.insertAdjacentElement("beforebegin", iframe);

	const checkbox = document.body.querySelector('[data-fieldname="signature_checkbox"]');
	checkbox.style.setProperty("--checkbox-size", "20px");
	checkbox.style.setProperty("--text-sm", "20px");
	checkbox.style.marginTop = "2rem";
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