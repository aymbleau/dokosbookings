// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Booking Contract Type", {
	refresh(frm) {
		frappe.require('bookings.bundle.js', function() {
			if (!frm.resources_editor) {
				const resources_area = $(frm.fields_dict.resources_html.wrapper);
				const has_write_permission = frappe.model.can_write(frm.doctype, frm.doc.name);
				frm.resources_editor = new bookings.ResourcesEditor(resources_area, frm, !has_write_permission);
			}
			frm.resources_editor.show();
		})

		frm.trigger("show_deposit_alert");
		frm.trigger("render_credit_rules");
	},

	render_credit_rules(frm) {
		if (!frm.credit_rules_table) {
			frm.credit_rules_table = new CreditRulesTable({ frm });
		}
		frm.credit_rules_table.refresh();
	},

	contract_template_selector(frm) {
		if (frm.doc.contract_template_selector) {
			frappe.db.get_value("Contract Template", frm.doc.contract_template_selector, "contract_terms", r => {
				frm.set_value("contract_template", r.contract_terms)
			})
		}
	},

	amendment_template_selector(frm) {
		if (frm.doc.amendment_template_selector) {
			frappe.db.get_value("Contract Template", frm.doc.amendment_template_selector, "contract_terms", r => {
				frm.set_value("amendment_template", r.contract_terms)
			})
		}
	},

	fixed_duration(frm) {
		// Reset the now-hidden duration so an open-ended type can't carry a stale value
		// that would give contracts created from it an unintended end date.
		if (!frm.doc.fixed_duration) {
			frm.set_value("contract_duration", 0);
		}
	},

	show_deposit_alert(frm) {
		frm.dashboard.clear_headline()
		if (!frm.doc.deposits?.length) {
			return
		}

		frappe.db.get_value("Booking Settings", "Booking Settings", "cart_company", (settings) => {
			if (settings.cart_company) {
				frappe.db.get_value("Company", settings.cart_company, "booking_deposit_account", (company) => {
					if (!company.booking_deposit_account) {
						frm.dashboard.set_headline(__("No booking deposit account is configured for company {0}", [settings.cart_company]), "orange")
					}
				})
			}
		})
	}
});

// The grid dispatches its row events to the child doctype's handlers
frappe.ui.form.on("Booking Contract Deposit", {
	deposits_add(frm) {
		frm.trigger("show_deposit_alert");
	},

	deposits_remove(frm) {
		frm.trigger("show_deposit_alert");
	},
});


class CreditRulesTable {
	constructor(opts) {
		Object.assign(this, opts);
	}

	refresh() {
		const wrapper = this.frm.get_field("booking_credit_rules_html").wrapper;
		wrapper.innerHTML = "";

		const root = document.createElement("div");
		root.classList.add("booking-resource-pricing");
		wrapper.appendChild(root);

		this.render_rows(root);

		const has_write = frappe.model.can_write(this.frm.doctype, this.frm.doc.name);
		if (has_write) {
			const btn_container = document.createElement("div");
			btn_container.classList.add("pricing-table-actions");

			const add_btn = document.createElement("button");
			add_btn.className = "btn btn-xs btn-secondary";
			add_btn.textContent = __("Add a credit rule");
			add_btn.addEventListener("click", () => this.add_edit_row());
			btn_container.appendChild(add_btn);

			root.appendChild(btn_container);
		}
	}

	render_rows(root) {
		const rows = this.frm.doc.booking_credit_rules || [];
		const has_write = frappe.model.can_write(this.frm.doctype, this.frm.doc.name);

		if (!rows.length) {
			const empty = document.createElement("div");
			empty.classList.add("empty-pricing-table");
			empty.textContent = __("No credit rules configured");
			root.appendChild(empty);
			return;
		}

		const container = document.createElement("div");
		container.classList.add("pricing-table-rows");

		rows.forEach((row) => {
			const card = document.createElement("div");
			card.classList.add("booking-pricing-table-row");

			// Icon
			const icon_el = document.createElement("div");
			icon_el.classList.add("pricing-row-icon");
			icon_el.innerHTML = frappe.utils.icon("es-line-calender", "lg");
			card.appendChild(icon_el);

			// Main content
			const main_el = document.createElement("div");
			main_el.classList.add("pricing-row-main");
			card.appendChild(main_el);

			const title_el = document.createElement("div");
			title_el.classList.add("pricing-row-title");
			title_el.textContent = row.booking_credit_type;
			main_el.appendChild(title_el);

			const subtitle_el = document.createElement("div");
			subtitle_el.classList.add("pricing-row-subtitle");
			const parts = [
				`${row.quantity} ${__("credit(s)")}`,
				__(row.recurrence),
			];
			if (row.expiration_days) {
				parts.push(__("expires after {0} days", [row.expiration_days]));
			}
			subtitle_el.textContent = parts.join(" · ");
			main_el.appendChild(subtitle_el);

			// Actions
			if (has_write) {
				const actions_el = document.createElement("div");
				actions_el.classList.add("pricing-row-actions");

				const edit_btn = document.createElement("button");
				edit_btn.classList.add("btn", "btn-link", "icon-btn", "pricing-table-row-edit");
				edit_btn.innerHTML = frappe.utils.icon("es-line-edit");
				edit_btn.addEventListener("click", () => this.add_edit_row(row));
				actions_el.appendChild(edit_btn);

				const delete_btn = document.createElement("button");
				delete_btn.classList.add("btn", "btn-link", "icon-btn", "pricing-table-row-delete");
				delete_btn.innerHTML = frappe.utils.icon("es-line-delete");
				delete_btn.addEventListener("click", () => {
					const remaining = this.frm.doc.booking_credit_rules.filter(r => r.name !== row.name);
					this.frm.clear_table("booking_credit_rules");
					remaining.forEach(r => this.frm.add_child("booking_credit_rules", r));
					this.frm.dirty();
					this.refresh();
				});
				actions_el.appendChild(delete_btn);

				card.appendChild(actions_el);
			}

			container.appendChild(card);
		});

		root.appendChild(container);
	}

	add_edit_row(row) {
		const is_edit = !!row;
		const dialog = new frappe.ui.Dialog({
			title: is_edit ? __("Edit credit rule") : __("Add a credit rule"),
			fields: [
				{
					label: __("Booking Credit Type"),
					fieldname: "booking_credit_type",
					fieldtype: "Link",
					options: "Booking Credit Type",
					reqd: 1,
					default: row?.booking_credit_type,
				},
				{
					label: __("Recurrence"),
					fieldname: "recurrence",
					fieldtype: "Select",
					options: "Once\nEvery Day\nEvery Week\nEvery Month\nEvery 3 Months\nEvery Billing Period",
					reqd: 1,
					default: row?.recurrence,
				},
				{
					fieldtype: "Column Break",
				},
				{
					label: __("Quantity"),
					fieldname: "quantity",
					fieldtype: "Int",
					reqd: 1,
					default: row?.quantity || 1,
				},
				{
					label: __("Expiration (Days)"),
					fieldname: "expiration_days",
					fieldtype: "Int",
					description: __("Leave empty if no expiration"),
					default: row?.expiration_days,
				},
			],
			primary_action_label: is_edit ? __("Update") : __("Add"),
			primary_action: (values) => {
				if (is_edit) {
					Object.assign(row, values);
				} else {
					this.frm.add_child("booking_credit_rules", values);
				}
				this.frm.dirty();
				this.refresh();
				dialog.hide();
			},
		});
		dialog.show();
	}
}
