// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

/* global bookings */

frappe.provide("bookings");

frappe.ui.form.on("Booking Resource", {
	setup(frm) {
		frm.set_query("google_calendar", function () {
			return {
				filters: {
					reference_document: "Resource Booking",
				},
			};
		});
	},
	refresh(frm) {
		frappe.require('bookings.bundle.js', function() {
			if (!frm.services_editor) {
				const services_area = $(frm.fields_dict.services_html.wrapper);
				const has_write_permission = frappe.model.can_write(frm.doctype, frm.doc.name);
				frm.services_editor = new bookings.ServicesEditor(services_area, frm, !has_write_permission);
			}
			frm.services_editor.show();

			if (!frm.linked_resources_editor) {
				frm.linked_resources_editor = new bookings.LinkedResourcesEditor(frm);
			}
			frm.linked_resources_editor.trigger();
		});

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
	},

	new_price_button(frm) {
		add_edit_row({ frm: frm })
	},

	simultaneous_bookings_allowed(frm) {
		if (frm.doc.simultaneous_bookings_allowed == 0) {
			frappe.throw(__("You must allow at least one booking per slot for this resource."))
		}
	}
});

const add_edit_row = ({ frm, row }) => {
	const dialog = new frappe.ui.Dialog({
		title: __("Add a new price for this booking resource"),
		fields: [
			{
				label: __("How much do you want to sell it ?"),
				fieldname: "rate",
				fieldtype: "Currency",
				placeholder: "10 €",
				default: row?.rate,
			},
			{
				label: __("For one"),
				fieldname: "uom",
				fieldtype: "Link",
				options: "UOM",
				placeholder: __("Hour"),
				reqd: 1,
				get_query: function () {
					return { query: "bookings.bookings.doctype.booking_settings.booking_settings.get_booking_uoms" };
				},
				default: row?.uom,
			},
			{
				label: __("It will be available with the following availability"),
				fieldname: "availability",
				fieldtype: "Link",
				reqd: 1,
				options: "Booking Availability",
				placeholder: __("General - Days and Hours"),
				description: __("This availability schedule will be used to display available slots on the customer portal."),
				default: row?.availability,
			},
			{
				label: __("Advanced Settings"),
				fieldname: "advanced_settings_section",
				fieldtype: "Section Break",
				collapsible: 1,
			},
			{
				label: __("Price List"),
				fieldname: "price_list",
				fieldtype: "Link",
				options: "Price List",
				placeholder: __("Standard Selling"),
				default: row?.price_list,
				get_query: { selling: 1 },
			},
			{
				label: __("Hide Price on Portal ?"),
				fieldname: "hide_price",
				fieldtype: "Check",
				default: row?.hide_price,
			},
		],
		primary_action_label: __("Add this price"),
		primary_action: () => {
			const values = dialog.get_values();
			if (!row) {
				frm.add_child("prices", values);
			} else {
				for (const price_row of frm.doc.prices) {
					if (price_row.name === row.name) {
						frappe.model.set_value(price_row.doctype, price_row.name, values);
						// Object.assign(price_row, values)
						break;
					}
				}
				frm.dirty();
			}
			frm.resource_prices && frm.resource_prices.refresh();
			dialog.hide();
		}
	});
	dialog.show()
}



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
	if (!frm.resource_prices) {
		frm.resource_prices = new ResourcePricingTable({ frm: frm });
	}

	frm.resource_prices.refresh()

	frm.set_query("uom", "prices", () => ({
		query: "bookings.bookings.doctype.booking_settings.booking_settings.get_booking_uoms"
	}));

	// frm.get_field("prices").grid.add_custom_button(label1, cb1);

	if (frm.doc.prices?.length === 0) {
		await frm.call("grab_prices_from_price_list");
		if (frm.doc.prices?.length) {
			frm.dirty();
		}
	}

	setupContractTypeLinks(frm);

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

class ResourcePricingTable {
	constructor(opts) {
		Object.assign(this, opts)
	}

	refresh() {
		const wrapper = this.frm.get_field("pricing_table_html").wrapper;
		wrapper.innerHTML = "";
		const root = document.createElement("div");
		root.classList.add("booking-resource-pricing");
		wrapper.appendChild(root);

		this.get_table_content();
		root.appendChild(this.content);

		this.get_disclaimer();
		root.appendChild(this.disclaimer);

		this.get_primary_action();
		this.get_secondary_action();

		const btn_container = document.createElement("div");
		btn_container.classList.add("pricing-table-actions");
		btn_container.append(this.primary_action);
		btn_container.append(document.createTextNode(" "));
		btn_container.append(this.secondary_action);
		root.appendChild(btn_container);

		this.frm.refresh_fields("pricing_table_html");
	}

	get_table_content() {
		const rows_content = this.frm.doc.prices.map((row) => {
			const container = document.createElement("div");
			container.classList.add("booking-pricing-table-row");

			const iconElement = document.createElement("div");
			iconElement.classList.add("pricing-row-icon");
			container.append(iconElement);
			iconElement.innerHTML = frappe.utils.icon("es-line-calender", "lg");

			const mainElement = document.createElement("div");
			mainElement.classList.add("pricing-row-main");
			container.appendChild(mainElement);

			const titleTemplate = __("1 × {0} costs {1}");
			const titleElement = document.createElement("div");
			titleElement.classList.add("pricing-row-title");
			mainElement.append(titleElement);
			titleElement.textContent = titleTemplate;
			titleElement.innerHTML = titleElement.innerHTML.replace(
				"{0}",
				'<template class="t0"></template>'
			);
			titleElement.innerHTML = titleElement.innerHTML.replace(
				"{1}",
				'<template class="t1"></template>'
			);
			const uomEl = document.createElement("strong");
			uomEl.textContent = __(row.uom);
			titleElement.querySelector("template.t0")?.replaceWith(uomEl);
			const priceEl = document.createElement("strong");
			priceEl.textContent = format_currency(
				row.rate,
				row.currency || frappe.boot.sysdefaults.currency
			);
			titleElement.querySelector("template.t1")?.replaceWith(priceEl);

			if (row.availability) {
				const bodyTemplate = __("Availability: {0}");
				const bodyElement = document.createElement("div");
				bodyElement.classList.add("pricing-row-subtitle");
				mainElement.append(bodyElement);
				bodyElement.textContent = bodyTemplate;
				bodyElement.innerHTML = bodyElement.innerHTML.replace(
					"{0}",
					"<template></template>"
				);
				const strong = document.createElement("strong");
				strong.textContent = row.availability;
				bodyElement.querySelector("template")?.replaceWith(strong);
			}

			const actionsElement = document.createElement("div");
			actionsElement.classList.add("pricing-row-actions");
			container.appendChild(actionsElement);

			const edit_button = document.createElement("button");
			edit_button.classList.add("btn", "btn-link", "icon-btn", "pricing-table-row-edit");
			edit_button.innerHTML = frappe.utils.icon("es-line-edit");
			edit_button.addEventListener("click", () => {
				this.edit_row(row);
			});

			const delete_button = document.createElement("button");
			delete_button.classList.add("btn", "btn-link", "icon-btn", "pricing-table-row-delete");
			delete_button.innerHTML = frappe.utils.icon("es-line-delete");
			delete_button.addEventListener("click", () => {
				const new_items = this.frm.doc.prices.filter((item) => item.name != row.name);
				this.frm.clear_table("prices");
				new_items.forEach((new_item) => {
					this.frm.add_child("prices", new_item);
				});
				this.frm.dirty();
				this.refresh();
			});

			const upDownButtons = document.createElement("div");
			upDownButtons.classList.add("pricing-row-move-buttons");
			const moveUpButton = document.createElement("button");
			upDownButtons.append(moveUpButton);
			moveUpButton.classList.add("btn", "btn-link", "btn-move");
			moveUpButton.innerHTML = frappe.utils.icon("es-line-up", "xs");
			moveUpButton.addEventListener("click", () => {
				this.move_rows([row.name], row.idx - 2);
			});
			const moveDownButton = document.createElement("button");
			upDownButtons.append(moveDownButton);
			moveDownButton.classList.add("btn", "btn-link", "btn-move");
			moveDownButton.innerHTML = frappe.utils.icon("es-line-down", "xs");
			moveDownButton.addEventListener("click", () => {
				this.move_rows([row.name], row.idx);
			});
			if (row.idx == 1) {
				moveUpButton.disabled = true;
			} else if (row.idx == this.frm.doc.prices.length) {
				moveDownButton.disabled = true;
			}

			actionsElement.appendChild(edit_button);
			actionsElement.appendChild(delete_button);
			actionsElement.appendChild(upDownButtons);

			return container;
		});

		const outerContainer = document.createElement("div");
		outerContainer.classList.add("pricing-table-rows");

		if (rows_content.length) {
			rows_content.forEach((r) => outerContainer.appendChild(r));
		} else {
			const emptyState = document.createElement("div");
			emptyState.classList.add("empty-pricing-table");
			emptyState.textContent = __("No prices added");
			outerContainer.appendChild(emptyState);
		}

		this.content = outerContainer;
	}

	get_disclaimer() {
		const disclaimer_text = __("The first line of the table is used as the default UOM");
		const disclaimer_container = document.createElement("div");
		disclaimer_container.classList.add("pricing-table-disclaimer");
		disclaimer_container.innerText = disclaimer_text;

		this.disclaimer = disclaimer_container;
	}

	get_primary_action() {
		const primary_action = () => this.frm.trigger("new_price_button")
		const label = __("Add a price");
		this.primary_action = document.createElement("button");
		this.primary_action.textContent = label;
		this.primary_action.className = "btn btn-xs btn-secondary";
		this.primary_action.name = "bookings-new-price";
		this.primary_action.onclick = primary_action;
	}


	get_secondary_action() {
		const secondary_action = () => openCreateUomDialog((name) => {
			const row = this.frm.get_field("prices").grid.add_new_row(null, null, null, { uom: name });
			frappe.model.set_value(row.doctype, row.name, "uom", name);
		});
		const label = __("Create {0}", [__("UOM")]);
		this.secondary_action = document.createElement("button");
		this.secondary_action.innerHTML = label + " " + frappe.utils.icon("es-line-add", "xs");
		this.secondary_action.className = "btn btn-xs btn-secondary";
		this.secondary_action.name = "bookings-create-uom";
		this.secondary_action.onclick = secondary_action;
	}

	edit_row(row) {
		add_edit_row({ frm: this.frm, row: row })
	}

	move_rows(/** @type {string[]} */ names, /** @type {number} */ targetIndex) {
		const grid = this.frm.grids.find((x) => x?.df.fieldname === "prices").grid;
		const data = grid.get_data();

		for (const name of names) {
			const oldIndex = data.findIndex((row) => row.name == name);
			const newIndex = Math.max(0, Math.min(data.length, targetIndex));
			// Remove 1 row at the old index
			const removed = data.splice(oldIndex, 1);
			// Insert it at the new index
			data.splice(newIndex, 0, ...removed);
		}

		// renum idx
		for (let i = 0; i < data.length; i++) {
			data[i].idx = i + 1;
		}

		grid.refresh();
		this.frm.dirty();
		// $(this.frm.wrapper).trigger("grid-move-row", [this.frm, row]);
		this.refresh();
	}
}

bookings.BadgesEditor = class {
	constructor(wrapper, frm, disable) {
		this.frm = frm;
		this.wrapper = wrapper;
		this.disable = disable;
		this.make_control(wrapper);
	}

	get_options() {
		const checked_options = this.frm.doc.badges?.map((a) => a.badge_type) ?? [];
		return frappe.db.get_list("Booking Badge Type", { filters: { disabled: 0 }, fields: ["name", "badge_image"] }).then((badge_types) => {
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


// Neop Integration
frappe.ui.form.on("Booking Resource", {
	refresh(frm) {
		frm.trigger("neop_setup_area_id_field");
	},
	async neop_setup_area_id_field(frm) {
		if (!frm.has_perm("write") || !frm.fields_dict.neop_area_id) {
			return;
		}

		frm.set_df_property("neop_area_id", "options", [
			{
				"label": __("Loading..."),
				"value": frm.doc.neop_area_id || "",
			},
		]);

		/** @type {any[]} */
		const res = await frappe.xcall("bookings.bookings.doctype.neop_integration_settings.neop_integration_settings.list_areas");
		res.unshift({
			"label": __("None"),
			"value": "",
		})
		frm.set_df_property("neop_area_id", "options", res);
	},
});
