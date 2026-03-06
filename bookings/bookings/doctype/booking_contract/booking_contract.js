// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.provide("bookings")

frappe.ui.form.on("Booking Contract", {
	onload(frm) {
		frm.page.clear_actions_menu();
		frm.set_query("print_format", function () {
			return {
				filters: {
					doc_type: frm.doc.doctype,
				},
			};
		});

		frm.set_query("customer_address", erpnext.queries.address_query);

		if (frm.is_new() && frm.doc.__run_link_triggers !== false) {
			frm.trigger("display_setup_options");
		}
	},

	setup(frm) {
		frappe.dynamic_link = {doc: frm.doc, fieldname: 'customer', doctype: 'Customer'}
		frm.set_query('contact_person', erpnext.queries.contact_query)

		frm.ignore_doctypes_on_cancel_all = ['Booking Deposit', 'Sales Order']
	},

	refresh(frm) {
		frm.page.clear_actions_menu();
		if (frm.doc.docstatus == 1) {
			frm.trigger("setup_buttons_after_validation");
		}

		if (frm.doc.contract_type) {
			frm.trigger("set_one_time_fees");
		}

		frappe.require('bookings.bundle.js', function() {
			frm.trigger("load_resources_editor");
			frm.trigger("load_services_editor");
		})

		frm.trigger("setup_headline");

		if (!frm.is_new()) {
			if (!frm.booking_credit_allocation_rules) {
				frm.booking_credit_allocation_rules = new BookingCreditAllocationRuleTable({frm: frm})
			}
			frm.booking_credit_allocation_rules.refresh()
		}
	},

	customer(frm) {
		erpnext.utils.get_party_details(frm);
	},

	contract_type(frm) {
		if (frm.doc.contract_type) {
			frappe.model.with_doc("Booking Contract Type", frm.doc.contract_type, r => {
				const doc = frappe.get_doc("Booking Contract Type", frm.doc.contract_type)
				frm.events.set_resources(frm, doc);

				frm.meta.fields.forEach(field => {
					if (!(frappe.model.table_fields + frappe.model.layout_fields).includes(field.fieldtype) && Object.keys(doc).includes(field.fieldname)) {
						frm.set_value(field.fieldname, doc[field.fieldname])
					}
				})

				frm.trigger("set_unit_price");
				frm.trigger("set_one_time_fees");
			})
		}
	},

	set_on_time_fees(frm) {
		frappe.db.get_value("Booking Contract Type", frm.doc.contract_type, "one_time_billing_item", r => {
			if (r && r.one_time_billing_item) {
				frm.toggle_display("one_time_fees", true);
			} else {
				frm.toggle_display("one_time_fees", false);
			}
		})
	},

	async set_unit_price(frm) {
		const r = await frappe.xcall("bookings.bookings.doctype.booking_contract.booking_contract.get_contract_pricing", {
			doc: frm.doc,
		});

		if (!r?.exc) {
			frm.set_value("recurring_rate", r.recurring_fee);
			frm.set_value("one_time_fees", r.one_time_fee);
			frm.set_value("deposit", r.deposit);
		}
	},

	load_resources_editor(frm) {
		const has_write_permission = frm.doc.docstatus == 0 && frappe.model.can_write(frm.doctype, frm.doc.name);
		if (!frm.resources_editor) {
			const resources_area = $(frm.fields_dict.resources_html.wrapper);
			frm.resources_editor = new bookings.ResourcesEditor(resources_area, frm, !has_write_permission);
		}
		frm.resources_editor.show(!has_write_permission);
	},

	set_resources(frm, doc) {
		frm.set_value("resources", []);
		doc.resources.forEach((template) => {
			const { booking_resource } = template;
			if (!frm.doc.resources.find((d) => d.booking_resource === booking_resource)) {
				frm.add_child("resources", { booking_resource });
			}
		})

		if (frm.resources_editor) {
			frm.resources_editor.refresh()
		}
	},

	load_services_editor(frm) {
		const has_write_permission = frm.doc.docstatus == 0 && frappe.model.can_write(frm.doctype, frm.doc.name);
		if (!frm.services_editor) {
			const services_area = $(frm.fields_dict.services_html.wrapper);
			frm.services_editor = new bookings.ServicesEditor(services_area, frm, !has_write_permission);
		}
		frm.services_editor.show(!has_write_permission);
	},

	set_services(frm) {
		frm.set_value("services", []);

		if (!frm.doc.resources.length && frm.services_editor) {
			frm.services_editor.refresh();
		} else {
			frm.doc.resources.forEach((template) => {
				frappe.model.with_doc("Booking Resource", template.booking_resource, () => {
					const doc = frappe.get_doc("Booking Resource", template.booking_resource)
					frm.events.add_services(frm, doc.services);
				})
			})
		}
	},

	add_services(frm, services) {
		services.forEach(row => {
			const { service } = row;
			if (!frm.doc.services.find((d) => d.service === service)) {
				frm.add_child("services", { service: service });
			}
		})

		// TODO: Handle refresh after update
		if (frm.services_editor) {
			frm.services_editor.refresh()
		}
	},

	contract_start_date(frm) {
		if (frm.doc.contract_start_date) {
			frappe.db.get_value("Booking Contract Type", frm.doc.contract_type, "contract_duration", r => {
				if (r && r.contract_duration) {
					frm.set_value("contract_end_date", frappe.datetime.add_days(
						frappe.datetime.add_months(frm.doc.contract_start_date, r.contract_duration), -1
					));
				}
			})
		}
	},

	resource_added(frm) {
		frm.trigger("set_services");
	},

	resource_removed(frm) {
		frm.trigger("set_services");
	},

	terminate_contract(frm) {
		frappe.call({
			method: "get_termination_date",
			doc: frm.doc
		}).then(res => {
			frappe.prompt([
				{
					fieldname: 'termination_date',
					label: __('Termination Date'),
					fieldtype: 'Date',
					reqd: 1,
					default: res.message
				}
			],
			function(data) {
				frappe.call({
					method: "terminate_contract",
					doc: frm.doc,
					args: {
						termination_date: data.termination_date
					}
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract terminated"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			}, __('Terminate this contract'), __('Validate'));
		})
	},

	amend_contract(frm) {
		const onload = (doc) => {
			doc.amended_contract = frm.doc.name;
			doc.amendment_start_date = frappe.datetime.now_date()
			doc.signature_datetime = null;
			doc.signatory = null;
			doc.signature = null;
			doc.signature_checkbox = 0;
			doc.contract = "";
			doc.status = "Draft";
			doc.route = null;
		}
		frm.copy_doc(onload, 1);
	},

	setup_buttons_after_validation(frm) {
		if (frm.doc.status == "Pending") {
			frm.page.add_action_item(__('Send to customer'), () => {
				frappe.call({
					method: "send_to_customer",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract sent to customer"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			});
		} else if (frm.doc.status == "Pending Signature") {
			frm.page.add_action_item(__('Resend to customer'), () => {
				frappe.call({
					method: "send_to_customer",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract sent to customer"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			});
		} else if (["Active", "Amended"].includes(frm.doc.status) && !frm.doc.amended_contract) {
			frm.page.add_action_item(__('Amend contract'), () => {
				frm.trigger("amend_contract")
			})

			frm.page.add_action_item(__('Terminate contract'), () => {
				frm.trigger("terminate_contract")
			})
		}

		if (["Pending", "Pending Signature"].includes(frm.doc.status)){
			frm.page.add_action_item(frm.doc.amended_contract ? __('Validate amendment') : __('Validate contract'), () => {
				frappe.call({
					method: "validate_contract",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract validated"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			})
		}
	},

	async display_setup_options(frm) {
		const contract_types = await frappe.xcall("frappe.client.get_list", {
			doctype: "Booking Contract Type",
			filters: { disabled: 0 },
			fields: ["name", "contract_type"],
			order_by: "contract_type asc",
			limit_page_length: 0,
		});

		const needs_customer = !frm.doc.customer;
		const total_steps = needs_customer ? 2 : 1;
		let current_step = 0;
		const data = {};

		const dialog = new frappe.ui.Dialog({
			fields: [{ fieldtype: "HTML", fieldname: "content" }],
			size: "large",
		});
		dialog.header.hide();

		const wrapper = dialog.get_field("content").wrapper;
		const style = document.createElement("style");
		style.textContent = `.contract-type-card {
			transition: box-shadow 0.2s ease, transform 0.2s ease;
			cursor: pointer;
		}
		.contract-type-card:hover {
			box-shadow: 0 0.75rem 1.5rem rgba(0, 0, 0, 0.075);
			transform: translateY(-2px);
		}`;
		wrapper.appendChild(style);

		let customer_control_ref = null;

		function render() {
			// Preserve customer value before clearing
			if (customer_control_ref) {
				data.customer = customer_control_ref.get_value();
			}
			wrapper.innerHTML = "";

			const container = document.createElement("div");
			container.className = "p-4";

			if (total_steps > 1) {
				// Progress dots
				const progress = document.createElement("div");
				progress.className = "slides-progress d-flex justify-content-center mb-4";
				progress.style.marginTop = "0";
				for (let i = 0; i < total_steps; i++) {
					const dot = document.createElement("div");
					dot.className = "slide-step";
					dot.style.cursor = "pointer";
					if (i === current_step) dot.classList.add("active");
					if (i < current_step) dot.classList.add("step-success");
					dot.innerHTML = `
						<div class="slide-step-indicator"></div>
						<div class="slide-step-complete">${frappe.utils.icon("tick", "xs")}</div>
					`;
					const step_index = i;
					dot.addEventListener("click", () => {
						if (step_index < current_step) {
							current_step = step_index;
							render();
						}
					});
					progress.appendChild(dot);
				}
				container.appendChild(progress);

				// Step counter
				const step_number = document.createElement("div");
				step_number.className = "small text-muted";
				step_number.textContent = __("Step {0} of {1}", [current_step + 1, total_steps]);
				container.appendChild(step_number);
			}

			if (current_step === 0) {
				render_contract_type_step(container);
			} else {
				render_customer_step(container);
			}

			wrapper.appendChild(container);
		}

		function render_contract_type_step(container) {
			const title = document.createElement("h3");
			title.className = "fw-semibold mb-4";
			title.textContent = __("Select a contract type");
			container.appendChild(title);

			if (!contract_types?.length) {
				const empty = document.createElement("div");
				empty.className = "text-center py-5";
				empty.innerHTML = `
					<p class="text-muted mb-3">${__("No contract type found")}</p>
				`;
				const create_btn = document.createElement("button");
				create_btn.className = "btn btn-primary btn-sm";
				create_btn.textContent = __("Create a Contract Type");
				create_btn.addEventListener("click", () => {
					dialog.hide();
					frappe.set_route("Form", "Booking Contract Type", "new");
				});
				empty.appendChild(create_btn);
				container.appendChild(empty);
				return;
			}

			// Search via Link field
			const search_wrapper = document.createElement("div");
			search_wrapper.className = "mb-3";
			container.appendChild(search_wrapper);

			function select_contract_type(value) {
				if (!value) return;
				data.contract_type = value;
				if (needs_customer) {
					current_step = 1;
					render();
				} else {
					finish();
				}
			}

			const search_control = frappe.ui.form.make_control({
				df: {
					fieldname: "contract_type_search",
					label: __("Contract Type"),
					fieldtype: "Link",
					options: "Booking Contract Type",
					placeholder: __("Search..."),
					get_query: () => ({ filters: { disabled: 0 } }),
				},
				parent: search_wrapper,
				render_input: true,
			});
			search_control.$input?.on("change", () => {
				const value = search_control.get_value();
				if (value) select_contract_type(value);
			});

			// Grid of contract type cards
			const grid = document.createElement("div");
			grid.className = "d-flex flex-wrap gap-3 mb-4";
			grid.style.maxHeight = "340px";
			grid.style.overflowY = "auto";

			contract_types.forEach((ct) => {
				const card = document.createElement("button");
				card.className =
					"contract-type-card d-flex align-items-center gap-2 rounded border p-3 text-start bg-white";
				card.style.cssText = "min-width: 180px; flex: 1 1 calc(33.333% - 1rem);";
				card.dataset.label = ct.contract_type;
				card.innerHTML = `
					<div class="text-primary d-flex align-items-center justify-content-center"
						style="width: 32px; height: 32px; background-color: var(--subtle-accent); border-radius: .375rem;">
						${frappe.utils.icon("es-line-text-document", "md")}
					</div>
					<span class="fw-semibold text-truncate">${frappe.utils.escape_html(ct.contract_type)}</span>
				`;
				card.addEventListener("click", () => select_contract_type(ct.name));
				grid.appendChild(card);
			});

			container.appendChild(grid);
		}

		function render_customer_step(container) {
			const title = document.createElement("h3");
			title.className = "fw-semibold mb-4";
			title.textContent = __("Select a customer");
			container.appendChild(title);

			const field_wrapper = document.createElement("div");
			field_wrapper.className = "mb-4";
			container.appendChild(field_wrapper);

			customer_control_ref = frappe.ui.form.make_control({
				df: {
					fieldname: "customer",
					label: __("Customer"),
					fieldtype: "Link",
					options: "Customer",
					reqd: true,
					placeholder: __("Select a customer..."),
				},
				parent: field_wrapper,
				render_input: true,
			});

			if (data.customer) {
				customer_control_ref.set_value(data.customer);
			}

			// Navigation
			const nav = document.createElement("div");
			nav.className = "d-flex justify-content-end gap-2 pt-2";

			const prev_btn = document.createElement("button");
			prev_btn.className = "btn btn-default";
			prev_btn.textContent = __("Previous");
			prev_btn.addEventListener("click", () => {
				current_step = 0;
				render();
			});
			nav.appendChild(prev_btn);

			const save_btn = document.createElement("button");
			save_btn.className = "btn btn-primary";
			save_btn.textContent = __("Save");
			save_btn.addEventListener("click", () => {
				const value = customer_control_ref.get_value();
				if (!value) {
					frappe.msgprint(__("Field {0} is required", [__("Customer")]));
					return;
				}
				data.customer = value;
				finish();
			});
			nav.appendChild(save_btn);

			container.appendChild(nav);
		}

		function finish() {
			dialog.hide();
			frm.set_value("contract_type", data.contract_type);
			if (data.customer) {
				frm.set_value("customer", data.customer);
			}
		}

		render();
		dialog.show();
	},

	setup_headline(frm) {
		if (frm.doc.contract_end_date) {
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline_alert(__("This contract is set to be terminated on {0}", [frappe.datetime.str_to_user(frm.doc.contract_end_date)]));
		}
	},
});


class BookingCreditAllocationRuleTable {
	constructor(opts) {
		Object.assign(this, opts)
	}

	async refresh() {
		this.data = []
		await this.get_data()

		this.get_table_content()

		const wrapper = this.frm.get_field("booking_credits_html").wrapper
		wrapper.innerHTML = ""
		wrapper.appendChild(this.content)

		if (this.frm.doc.docstatus == 0) {
			this.get_primary_action()

			const btn_container = document.createElement("div");
			btn_container.classList.add("my-2", "py-2");
			btn_container.append(this.primary_action)
			wrapper.appendChild(btn_container)
		}
	}

	async get_data() {
		this.data = await frappe.db.get_list("Booking Credit Allocation Rule", { filters: { booking_contract: this.frm.doc.name }, fields: ["name", "recurrence", "expiration_days", "quantity", "booking_credit_type", "start_date"]})
	}

	get_table_content() {
		const container = document.createElement("div");
		container.classList.add("booking-credit-rules");

		const rows_content = this.data.map(row => {
			const card = document.createElement("div");
			card.className = "card shadow-sm m-1";

			card.innerHTML = `
				<div class="info-item">
					${frappe.utils.icon("calendar", "sm")}
					<div>
						<div class="info-label">${__('Booking Credit Type')}</div>
						<div class="info-value">${row.booking_credit_type}</div>
					</div>
				</div>

				<div class="info-item">
					${frappe.utils.icon("refresh", "sm")}
					<div>
						<div class="info-label">${__('Recurrence')}</div>
						<div class="info-value">${__(row.recurrence)}</div>
					</div>
				</div>

				<div class="info-item w-100">
					${frappe.utils.icon("today", "sm", null, null, "ml-0")}
					<div class="row w-100">
						<div class="col-12 col-sm-6">
							<div class="info-label">${__('Starts On')}</div>
							<div class="info-value">${frappe.datetime.str_to_user(row.start_date)}</div>
						</div>
						<div class="col-12 col-sm-6">
							<div class="info-label">${__('Expiration')}</div>
							<div class="info-value">${row.expiration_days} jours</div>
						</div>
					</div>
				</div>

				<div class="info-item">
					${frappe.utils.icon("quantity-1", "sm")}
					<div>
						<div class="info-label">${__('Allocated credits')}</div>
						<div class="info-value">${row.quantity}</div>
					</div>
				</div>
			`;

			if (this.frm.doc.docstatus == 0) {
				const buttons = document.createElement("div");
				buttons.classList.add("flex", "p-1")

				const edit_button = document.createElement("div");
				edit_button.classList.add("ml-auto", "pricing-table-row-edit")
				edit_button.innerHTML = frappe.utils.icon("es-line-edit")
				edit_button.addEventListener("click", () => {
					this.add_edit_row(row)
				})

				const delete_button = document.createElement("div");
				delete_button.classList.add("ml-2", "pricing-table-row-delete")
				delete_button.innerHTML = frappe.utils.icon("es-line-delete")
				delete_button.addEventListener("click", () => {
					frappe.call({
						method: "bookings.bookings.doctype.booking_contract.booking_contract.delete_booking_credit_allocation_rule",
						args: {
							docname: row.name
						}
					}).then(() => {
						this.refresh()
					})
				})

				buttons.appendChild(edit_button)
				buttons.appendChild(delete_button)
				card.appendChild(buttons)
			}

			container.appendChild(card)

			return container
		})

		const outerContainer = document.createElement("div");
		outerContainer.classList.add("my-4");

		if (rows_content.length) {
			rows_content.forEach(r => outerContainer.appendChild(r))
		} else {
			const emptyState = document.createElement("div");
			emptyState.classList.add("my-2", "py-2", "d-flex", "empty-pricing-table");
			const emptyStateText = document.createElement("div");
			emptyStateText.classList.add("m-auto", "empty-pricing-table-text")
			emptyStateText.textContent = __("No credits allocations for this contract")
			emptyState.appendChild(emptyStateText)
			outerContainer.appendChild(emptyState);
		}

		this.content = outerContainer
	}

	get_primary_action() {
		const primary_action = () => this.add_edit_row();
		const label = __("Add a rule");
		this.primary_action = document.createElement("button");
		this.primary_action.textContent = label;
		this.primary_action.className = "btn btn-xs btn-secondary";
		this.primary_action.name = "bookings-new-rule";
		this.primary_action.onclick = primary_action;
	}

	async add_edit_row(row) {
		const doc = { value: {}}
		if (row) {
			await frappe.model.with_doc("Booking Credit Allocation Rule", row.name)
			Object.assign(doc.value, frappe.get_doc("Booking Credit Allocation Rule", row.name), row)
		} else {
			Object.assign(doc.value, {
				start_date: this.frm.doc.contract_start_date,
				customer: this.frm.doc.customer,
				booking_contract: this.frm.doc.name
			}, row)
		}

		const dialog = new frappe.ui.Dialog({
			title: __("Add a new booking credit allocation rule"),
			fields: [
				{
					label: __("Quantity ?"),
					fieldname: "quantity",
					fieldtype: "Int",
					placeholder: "1",
					reqd: 1,
					default: doc.value?.quantity || 1
				},
				{
					label: __("Booking Credit Type ?"),
					fieldname: "booking_credit_type",
					fieldtype: "Link",
					options: "Booking Credit Type",
					placeholder: __("Daily Coworking Pass"),
					reqd: 1,
					default: doc.value?.booking_credit_type
				},
				{
					label: __("Recurrence ?"),
					fieldname: "recurrence",
					fieldtype: "Select",
					options: "Once\nEvery Day\nEvery Week\nEvery Month\nEvery Billing Period",
					placeholder: __("Every Month"),
					reqd: 1,
					default: doc.value?.recurrence
				},
				{
					label: __("Expires after (Days) ?"),
					fieldname: "expiration_days",
					fieldtype: "Int",
					placeholder: "90",
					description: __("Leave empty if no expiration"),
					default: doc.value?.expiration_days
				},
				{
					label: __("The allocation starts on ?"),
					fieldname: "start_date",
					fieldtype: "Date",
					default: doc.value?.start_date,
					reqd: 1
				},
				{
					label: __("Customer"),
					fieldname: "customer",
					fieldtype: "Link",
					options: "Customer",
					default: doc.value?.customer,
					hidden: 1
				},
				{
					label: __("Booking Contract"),
					fieldname: "booking_contract",
					fieldtype: "Link",
					option: "Booking Contract",
					default: doc.value?.booking_contract,
					hidden: 1
				}
			],
			primary_action_label: __("Add this rule"),
			primary_action: () => {
				console.log(doc)
				frappe.call({
					method: "bookings.bookings.doctype.booking_contract.booking_contract.create_update_booking_credit_allocation_rule",
					args: {
						data: dialog.get_values(),
						docname: doc.value?.name
					}
				}).then(() => {
					this.refresh()
				})
				dialog.hide();
			}
		});
		dialog.show()
	}
}