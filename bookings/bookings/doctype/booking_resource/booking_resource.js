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

		if (!frm.badges_editor) {
			const badges_area = $(frm.fields_dict.badges_html.wrapper);
			const has_write_permission = frappe.model.can_write(frm.doctype, frm.doc.name);
			frm.badges_editor = new bookings.BadgesEditor(badges_area, frm, !has_write_permission);
		}
		frm.badges_editor.show();

		if (!frm.doc.disabled && frm.doc.route) {
			frm.web_link?.remove?.();
			frm.add_web_link("/" + frm.doc.route);
		}

		if (frm.doc.prices?.length === 0) {
			frm.set_intro(__("Make sure to have at least one price for this resource, or disable it."), "red");
		}

		setupPriceTable(frm);

		if (!frm.doc.item_group) {
			frm.trigger("set_item_group")
		}
	},

	on_tab_change(frm) {
		frm.services_editor?.multicheck?.refresh();
	},

	set_item_group(frm) {
		frappe.call({
			method: "get_item_group",
			doc: frm.doc
		}).then(r => {
			frm.set_value("item_group", r.message)
		})
	}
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
	frm.set_query("uom", "prices", () => ({
		query: "erpnext.venue.doctype.venue_settings.venue_settings.get_booking_uoms"
	}));

	const cb1 = () => openCreateUomDialog((name) => {
		const row = frm.get_field("prices").grid.add_new_row(null, null, null, { uom: name });
		frappe.model.set_value(row.doctype, row.name, "uom", name);
	});
	const label1 = __("Create {0}", [__("UOM")]);
	const btn1 = document.createElement("button");
	btn1.textContent = label1;
	btn1.className = "btn btn-xs btn-secondary";
	btn1.name = "bookings-create-uom";
	btn1.onclick = cb1;
	const $wrapper = frm.get_field("prices").grid.wrapper.find(".grid-buttons");
	$wrapper.find("[name='bookings-create-uom']").remove();
	$wrapper.append(btn1);
	// frm.get_field("prices").grid.add_custom_button(label1, cb1);

	if (frm.doc.prices?.length === 0) {
		await frm.call("grab_prices_from_price_list");
		if (frm.doc.prices?.length) {
			frm.dirty();
		}
	}

	setupContractTypeLinks(frm);

	// const cb2 = () => {
	// 	frm.call("grab_prices_from_price_list");
	// };
	// const label2 = ("Fetch Prices");
	// frm.get_field("prices").grid.add_custom_button(label2, cb2, "top");
}


async function setupContractTypeLinks(frm) {
	const $wrapper = frm.get_field("html_contract_types").$wrapper;

	if (!frm.doc.__islocal) {
		const contract_types = await frappe.xcall("bookings.api.grab_contract_types", { booking_resource: frm.doc.name });
		$wrapper.empty();

		if (contract_types.length === 0) {
			return;
		}

		frm.toggle_display("hidden_section", 1)

		const title = document.createElement("div");
		title.classList.add("control-label");
		title.textContent = __("Booking Contract Types");
		$wrapper.append(title);

		const ul = document.createElement("ul");
		$wrapper.append(ul);

		for (const contract_type of contract_types) {
			const li = document.createElement("li");
			const a = document.createElement("a");
			li.appendChild(a);
			ul.append(li);

			a.textContent = contract_type;
			a.href = frappe.utils.get_form_link("Booking Contract Type", contract_type);
		}
	} else {
		$wrapper.empty();
	}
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


bookings.BadgesEditor = class {
	constructor(wrapper, frm, disable) {
		this.frm = frm;
		this.wrapper = wrapper;
		this.disable = disable;
		this.make_control(wrapper);
	}

	get_options() {
		const checked_options = this.frm.doc.badges?.map((a) => a.badge_type) ?? [];
		return frappe.db.get_list("Booking Badge Type", { fields: ["name", "badge_image"] }).then((badge_types) => {
			return badge_types.map((badge_type) => {
				return {
					label: frappe.get_avatar(
						null,
						__(badge_type.name),
						badge_type.badge_image
					) + " " + __(badge_type.name),
					value: badge_type.name,
					checked: checked_options.includes(badge_type.name),
				};
			});
		});
	}

	async make_control(wrapper) {
		this.multicheck = frappe.ui.form.make_control({
			parent: wrapper,
			df: {
				fieldname: "badges_multicheck",
				fieldtype: "MultiCheck",
				select_all: true,
				columns: "15rem",
				sort_options: true,
				get_data: () => this.get_options(),
				on_change: () => this.set_badges_in_table(),
			},
			render_input: true,
		});

		let original_func = this.multicheck.make_checkboxes;
		this.multicheck.make_checkboxes = () => {
			original_func.call(this.multicheck);
			this.multicheck.$wrapper.on("click", ".checkbox .label-area", (e) => {
				const name = $(e.target).data("unit");
				if (name) {
					frappe.set_route("Form", "Booking Badge Type", name);
				}
				e.preventDefault();
			});
		};

		const $create_badge_btn = $(`<button class="btn btn-xs btn-default">`);
		$create_badge_btn.text(__("Create {0}", [__("Badge Type")]));
		$create_badge_btn.append(" " + frappe.utils.icon("es-line-add", "xs"));
		$create_badge_btn.on("click", async () => {
			await frappe.new_doc("Booking Badge Type");
		});
		this.multicheck.$select_buttons.append($create_badge_btn);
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
		let resource_badges = (this.frm.doc.badges || []).map((a) => a.badge_type);
		this.multicheck.selected_options = resource_badges;
		this.multicheck.refresh_input();
	}

	set_badges_in_table() {
		this.frm.doc.badges = this.frm.doc.badges ?? [];
		let resource_badges = this.frm.doc.badges;
		let checked_options = this.multicheck.get_checked_options();
		console.log(resource_badges, checked_options)

		resource_badges.map((badge_doc) => {
			if (!checked_options.includes(badge_doc.badge_type)) {
				frappe.model.clear_doc(badge_doc.doctype, badge_doc.name);
			}
		});

		checked_options.map((badge) => {
			if (!resource_badges.find((d) => d.badge_type === badge)) {
				this.frm.add_child("badges", { badge_type: badge });
			}
		});

		this.frm.dirty();
	}
};