frappe.provide("bookings")

bookings.ServicesEditor = class {
	constructor(wrapper, frm, disable) {
		this.frm = frm;
		this.wrapper = wrapper;
		this.disable = disable;
		this.make_control(wrapper);
	}

	get_options() {
		const checked_options = this.frm.doc.services?.map((a) => a.service) ?? [];
		return frappe.db.get_list("Booking Service", { limit: 9999 }).then((services) => {
			return services.map((service) => {
				return {
					label: __(service.name),
					value: service.name,
					checked: checked_options.includes(service.name),
				};
			});
		});
	}

	async make_control(wrapper) {
		this.multicheck = frappe.ui.form.make_control({
			parent: wrapper,
			df: {
				fieldname: "services_multicheck",
				fieldtype: "MultiCheck",
				select_all: true,
				columns: "15rem",
				sort_options: true,
				get_data: () => this.get_options(),
				on_change: () => this.set_services_in_table(),
			},
			render_input: true,
		});

		let original_func = this.multicheck.make_checkboxes;
		this.multicheck.make_checkboxes = () => {
			original_func.call(this.multicheck);
			this.multicheck.$wrapper.on("click", ".checkbox .label-area", (e) => {
				const name = $(e.target).data("unit");
				if (name) {
					frappe.set_route("Form", "Booking Service", name);
				}
				e.preventDefault();
			});
			this.set_enable_disable();
		};

		const $create_service_btn = $(`<button class="btn btn-xs btn-default">`);
		$create_service_btn.text(__("Create {0}", [__("Service")]));
		$create_service_btn.append(" " + frappe.utils.icon("es-line-add", "xs"));
		$create_service_btn.on("click", async () => {
			await frappe.new_doc("Booking Service");
		});
		this.multicheck.$select_buttons.append($create_service_btn);
	}

	set_enable_disable() {
		$(this.wrapper)
			.find('input[type="checkbox"]')
			.attr("disabled", this.disable ? true : false);
	}

	show(disable) {
		this.disable = disable;
		this.refresh();
		this.set_enable_disable();
	}

	refresh() {
		let resource_services = (this.frm.doc.services || []).map((a) => a.service);
		this.multicheck.selected_options = resource_services;
		this.multicheck.refresh_input();
	}

	set_services_in_table() {
		this.frm.doc.services = this.frm.doc.services ?? [];
		let resource_services = this.frm.doc.services;
		let checked_options = this.multicheck.get_checked_options();

		resource_services.map((service_doc) => {
			if (!checked_options.includes(service_doc.service)) {
				frappe.model.clear_doc(service_doc.doctype, service_doc.name);
			}
		});

		checked_options.map((service) => {
			if (!resource_services.find((d) => d.service === service)) {
				this.frm.add_child("services", { service });
			}
		});

		this.frm.dirty();
	}
};