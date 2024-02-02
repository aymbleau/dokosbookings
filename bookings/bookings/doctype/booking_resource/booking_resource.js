// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

/* global bookings */

frappe.provide("bookings");

frappe.ui.form.on("Booking Resource", {
	refresh(frm) {
		if (!frm.services_editor) {
			const services_area = $(frm.fields_dict.services_html.wrapper);
			const has_write_permission = frappe.model.can_write(frm.doctype, frm.doc.name);
			frm.services_editor = new bookings.ServicesEditor(services_area, frm, !has_write_permission);
		}
		frm.services_editor.show();

		if (!frm.doc.disabled && frm.doc.route) {
			frm.web_link?.remove?.();
			frm.add_web_link("/" + frm.doc.route);
		}

		setupPriceTable(frm);
		frm.get_field("new_prices").$wrapper.hide();

		if (frm.doc.__onload?.current_prices) {
			if (frm.doc.__onload.current_prices?.length === 0) {
				frm.set_intro(__("Make sure to have at least one price for this resource, or disable it."), "red");
			}
		}
	},

	before_save(frm) {
		frm.doc.new_prices = JSON.stringify(frm.prices_html_control.get_value());
	},

	on_tab_change(frm) {
		frm.services_editor?.multicheck?.refresh();
	},
});


async function openCreateUomDialog(callback) {
	const dialog = new frappe.ui.Dialog({
		title: __("Create {0}", [__("UOM")]),
		fields: [
			{
				fieldname: "label",
				label: __("Label"),
				description: __("e.g. Hour, Half-Day, 1h30"),
				fieldtype: "Data",
				reqd: 1,
			},
			{
				fieldname: "duration",
				fieldtype: "Duration",
				label: __("Duration"),
				hide_seconds: 1,
				hide_days: 1,
				reqd: 1,
			},
		],
		primary_action_label: __("Create"),
		primary_action: async (values) => {
			const { label, duration: duration_in_seconds } = values;
			const name = await frappe.xcall("bookings.api.create_time_uom", { label, duration_in_seconds });
			dialog.hide();
			callback(name);
		},
	});
	dialog.show();
}

async function setupPriceTable(frm) {
	const wrapper = frm.get_field("prices_html").$wrapper.get(0);
	wrapper.innerHTML = "";
	await frappe.model.with_doctype("Booking Resource Pricing");

	const fields = [];
	for (const df of frappe.get_meta("Booking Resource Pricing").fields) {
		const field = frappe.meta.get_docfield("Booking Resource Pricing", df.fieldname, frm.doc.name);
		if (field) {
			fields.push(field);
		}

		if (df.fieldname === "uom") {
			field.get_query = () => ({
				query: "erpnext.venue.doctype.venue_settings.venue_settings.get_booking_uoms"
			});
		}
	}

	frappe.meta.make_docfield_copy_for(frm.doc.doctype, frm.doc.name, [
		{
			parent: frm.doc.doctype,
			parentfield: "fields",
			parenttype: "DocType",
			fieldname: "prices_input",
			fieldtype: "Table",
			label: "Prices",
			options: "Booking Resource Pricing",
			fields: fields,
		},
	]);
	const df = frappe.meta.get_docfield(frm.doc.doctype, "prices_input", frm.doc.name);

	frm.prices_html_control = frappe.ui.form.make_control({
		parent: wrapper,
		df: { ...df, data: frm.doc.__onload?.current_prices },
		render_input: true,
	});
	frm.prices_html_control.$wrapper.get(0).addEventListener("click", () => frm.dirty(), { capture: true });

	const btn = document.createElement("button");
	btn.classList.add("btn", "btn-secondary", "btn-xs");
	btn.textContent = __("Create {0}", [__("UOM")]);
	btn.addEventListener("click", () => {
		openCreateUomDialog((name) => {
			frm.prices_html_control.grid.add_new_row(null, null, null, { uom: name });
		});
	});
	wrapper.appendChild(btn);
}


bookings.ServicesEditor = class {
	constructor(wrapper, frm, disable) {
		this.frm = frm;
		this.wrapper = wrapper;
		this.disable = disable;
		this.make_control(wrapper);
	}

	get_options() {
		const checked_options = this.frm.doc.services?.map((a) => a.service) ?? [];
		return frappe.db.get_list("Booking Service").then((services) => {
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

	show() {
		this.refresh();
		this.set_enable_disable();
	}

	refresh() {
		let resource_services = (this.frm.doc.services || []).map((a) => a.service);
		this.multicheck.selected_options = resource_services;
		this.multicheck.refresh_input();
		// this.multicheck.refresh();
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
				let service_doc = frappe.model.add_child(this.frm.doc, "Booking Services", "services");
				service_doc.service = service;
			}
		});

		this.frm.dirty();
	}

	// get_services() {
	// 	return {
	// 		checked_services: this.multicheck.get_checked_options(),
	// 		unchecked_services: this.multicheck.get_unchecked_options(),
	// 	};
	// }
};