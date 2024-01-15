// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.provide("bookings")

frappe.ui.form.on("Booking Resource", {
	refresh(frm) {
		if (!frm.services_editor) {
			const services_area = $(frm.fields_dict.services_html.wrapper);
			frm.services_editor = new bookings.ServicesEditor(services_area, frm);
		}
		frm.services_editor.show();
	},
});


bookings.ServicesEditor = class {
	constructor(wrapper, frm, disable) {
		this.frm = frm;
		this.wrapper = wrapper;
		this.disable = disable;
		let resource_services = this.frm.doc.services ? this.frm.doc.services.map((a) => a.service) : [];
		this.multicheck = frappe.ui.form.make_control({
			parent: wrapper,
			df: {
				fieldname: "roles",
				fieldtype: "MultiCheck",
				select_all: true,
				columns: "15rem",
				get_data: () => {
					return frappe.db.get_list("Booking Service")
						.then((services) => {
							return services.map((service) => {
								return {
									label: __(service.name),
									value: service.name,
									checked: resource_services.includes(service.name),
								};
							});
						});
				},
				on_change: () => {
					this.set_services_in_table();
					this.frm.dirty();
				},
			},
			render_input: true,
		});

		let original_func = this.multicheck.make_checkboxes;
		this.multicheck.make_checkboxes = () => {
			original_func.call(this.multicheck);
			this.multicheck.$wrapper.find(".label-area").click((e) => {
				let role = $(e.target).data("unit");
				role && this.show_description(role);
				e.preventDefault();
			});
		};
	}
	set_enable_disable() {
		$(this.wrapper)
			.find('input[type="checkbox"]')
			.attr("disabled", this.disable ? true : false);
	}
	show() {
		this.reset();
		this.set_enable_disable();
	}

	async show_description(service) {
		if (!this.service_description_dialog) {
			this.make_service_description_dialog();
		}
		$(this.service_description_dialog.body).empty();

		const description = await frappe.db.get_value("Booking Service", service, "description")
		const $body = $(this.service_description_dialog.body);
		$body.html(description.message.description)
		this.service_description_dialog.set_title(__(service));
		this.service_description_dialog.show();
	}
	make_service_description_dialog() {
		this.service_description_dialog = new frappe.ui.Dialog({
			title: __("Description"),
			size: "large"
		});
	}
	reset() {
		let resource_services = (this.frm.doc.services || []).map((a) => a.service);
		this.multicheck.selected_options = resource_services;
		this.multicheck.refresh_input();
	}
	set_services_in_table() {
		let resource_services = this.frm.doc.services || [];
		let checked_options = this.multicheck.get_checked_options();
		resource_services.map((service_doc) => {
			if (!checked_options.includes(service_doc.service)) {
				frappe.model.clear_doc(service_doc.doctype, service_doc.name);
			}
		});
		checked_options.map((service) => {
			if (!resource_services.find((d) => d.service === service)) {
				let service_doc = frappe.model.add_child(this.frm.doc, "Booking Services", "services");
				service_doc.service = service;
			}
		});
	}
	get_services() {
		return {
			checked_services: this.multicheck.get_checked_options(),
			unchecked_services: this.multicheck.get_unchecked_options(),
		};
	}
};