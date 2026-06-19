// Copyright (c) 2025, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Credit Type", {
	setup(frm) {
		frm.set_query("uom", "conversion_table", function (doc) {
			return {
				query: "bookings.bookings.doctype.booking_settings.booking_settings.get_booking_uoms",
			};
		});

		// Only offer UOMs actually configured on the invoiced item so the credit type
		// stays consistent with what is sold (work item #181).
		frm.set_query("uom", function (doc) {
			if (!doc.item) {
				frappe.throw(__("Please select an item first."));
			}
			return {
				query: "bookings.bookings.doctype.booking_credit_type.booking_credit_type.get_item_uoms",
				filters: { item: doc.item },
			};
		});
	},

	item(frm) {
		// A UOM picked for the previous item may not exist on the new one.
		if (frm.doc.uom) {
			frm.set_value("uom", null);
		}
	},

	refresh(frm) {
		if (!frm.conversion_rules) {
			frm.conversion_rules = new ConversionRuleTable({ frm: frm });
		}

		frm.conversion_rules.refresh();
	},

	new_rule_button(frm) {
		add_edit_conversion_rule({ frm });
	},
});

const add_edit_conversion_rule = ({ frm, row }) => {
	const dialog = new frappe.ui.Dialog({
		title: row
			? __("Edit conversion rule")
			: __("Add a new conversion rule for this credit type"),
		fields: [
			{
				label: __("How many credits should be used ?"),
				fieldname: "credits",
				fieldtype: "Int",
				placeholder: "1",
				reqd: 1,
				default: row?.credits,
			},
			{
				label: __("Against one"),
				fieldname: "uom",
				fieldtype: "Link",
				options: "UOM",
				placeholder: "Unit",
				reqd: 1,
				get_query: function () {
					return {
						query: "bookings.bookings.doctype.booking_settings.booking_settings.get_booking_uoms",
					};
				},
				default: row?.uom,
			},
			{
				label: __("For this resource"),
				fieldname: "booking_resource",
				fieldtype: "Link",
				options: "Booking Resource",
				reqd: 1,
				default: row?.booking_resource,
			},
		],
		primary_action_label: row ? __("Update") : __("Add this rule"),
		primary_action: () => {
			const values = dialog.get_values();
			if (!row) {
				frm.add_child("conversion_table", values);
			} else {
				frappe.model.set_value(row.doctype, row.name, values);
				frm.dirty();
			}
			frm.conversion_rules?.refresh();
			dialog.hide();
		},
	});
	dialog.show();
};

class ConversionRuleTable {
	constructor(opts) {
		Object.assign(this, opts);
	}

	refresh() {
		const wrapper = this.frm.get_field("conversion_table_html").wrapper;
		wrapper.innerHTML = "";
		const root = document.createElement("div");
		root.classList.add("conversion-rule-table");
		wrapper.appendChild(root);

		this.get_table_content();
		root.appendChild(this.content);

		this.frm.refresh_fields("conversion_table_html");
	}

	get_table_content() {
		const rows = this.frm.doc.conversion_table || [];
		const rows_content = rows.map((row) => {
			const container = document.createElement("div");
			container.classList.add("conversions-table-row");

			const labelElement = document.createElement("span");
			labelElement.classList.add("conversions-table-row-label");
			labelElement.innerHTML =
				frappe.utils.icon("es-line-check") +
				"&nbsp;" +
				__("<strong>{0}</strong> credit gives access to 1", [row.credits || "0"]) +
				"&nbsp;" +
				__("<strong>{0}</strong> of", [__(row.uom)]) +
				"&nbsp;" +
				`<strong>${frappe.utils.escape_html(row.booking_resource)}</strong>`;
			container.appendChild(labelElement);

			const actionsElement = document.createElement("div");
			actionsElement.classList.add("conversions-row-actions");
			container.appendChild(actionsElement);

			const edit_button = document.createElement("button");
			edit_button.classList.add(
				"btn", "btn-link", "icon-btn", "conversions-row-edit"
			);
			edit_button.innerHTML = frappe.utils.icon("es-line-edit");
			edit_button.addEventListener("click", () => {
				add_edit_conversion_rule({ frm: this.frm, row });
			});

			const delete_button = document.createElement("button");
			delete_button.classList.add(
				"btn", "btn-link", "icon-btn", "conversions-row-delete"
			);
			delete_button.innerHTML = frappe.utils.icon("es-line-delete");
			delete_button.addEventListener("click", () => {
				const remaining = this.frm.doc.conversion_table.filter(
					(item) => item.name != row.name
				);
				this.frm.clear_table("conversion_table");
				remaining.forEach((item) => {
					this.frm.add_child("conversion_table", item);
				});
				this.frm.dirty();
				this.refresh();
			});

			const move_buttons = document.createElement("div");
			move_buttons.classList.add("conversions-row-move-buttons");

			const move_up = document.createElement("button");
			move_up.classList.add("btn", "btn-link", "btn-move");
			move_up.innerHTML = frappe.utils.icon("es-line-up", "xs");
			move_up.addEventListener("click", () => {
				this.move_row(row.name, row.idx - 2);
			});

			const move_down = document.createElement("button");
			move_down.classList.add("btn", "btn-link", "btn-move");
			move_down.innerHTML = frappe.utils.icon("es-line-down", "xs");
			move_down.addEventListener("click", () => {
				this.move_row(row.name, row.idx);
			});

			if (row.idx === 1) {
				move_up.disabled = true;
			} else if (row.idx === rows.length) {
				move_down.disabled = true;
			}

			move_buttons.appendChild(move_up);
			move_buttons.appendChild(move_down);

			actionsElement.appendChild(edit_button);
			actionsElement.appendChild(delete_button);
			actionsElement.appendChild(move_buttons);

			return container;
		});

		const outerContainer = document.createElement("div");
		outerContainer.classList.add("conversions-table-rows");

		if (rows_content.length) {
			rows_content.forEach((r) => outerContainer.appendChild(r));
		} else {
			const emptyState = document.createElement("div");
			emptyState.classList.add("empty-conversion-table");
			emptyState.textContent = __("No rules added");
			outerContainer.appendChild(emptyState);
		}

		this.content = outerContainer;
	}

	move_row(name, targetIndex) {
		const grid = this.frm.grids.find(
			(x) => x?.df.fieldname === "conversion_table"
		).grid;
		const data = grid.get_data();

		const oldIndex = data.findIndex((row) => row.name == name);
		if (oldIndex === -1) return;
		const newIndex = Math.max(0, Math.min(data.length, targetIndex));
		const removed = data.splice(oldIndex, 1);
		data.splice(newIndex, 0, ...removed);

		for (let i = 0; i < data.length; i++) {
			data[i].idx = i + 1;
		}

		grid.refresh();
		this.frm.dirty();
		this.refresh();
	}
}
