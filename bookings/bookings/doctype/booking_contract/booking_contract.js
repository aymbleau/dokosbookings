// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.provide("bookings")

// Pricing fields the contract creation assistant collects itself. When the assistant drives
// creation it writes these onto the form directly, so the contract type's own defaults must
// not overwrite them — issue #175: a deposit entered in the assistant was wiped because the
// contract type has no deposit and the async field copy below reset it to 0.
const WIZARD_PRICING_FIELDS = ["recurring_rate", "one_time_fees", "deposit"];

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

		frm.set_query('item_code', 'additional_items', () => ({
			filters: { is_recurring_item: 1, disabled: 0 },
		}));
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
					if (frm._skip_pricing_fetch && WIZARD_PRICING_FIELDS.includes(field.fieldname)) return;
					if (!(frappe.model.table_fields + frappe.model.layout_fields).includes(field.fieldtype) && Object.keys(doc).includes(field.fieldname)) {
						frm.set_value(field.fieldname, doc[field.fieldname])
					}
				})

				frm.trigger("set_unit_price");
				frm.trigger("set_one_time_fees");
			})
		}
	},

	set_one_time_fees(frm) {
		frappe.db.get_value("Booking Contract Type", frm.doc.contract_type, "one_time_billing_item", r => {
			if (r && r.one_time_billing_item) {
				frm.toggle_display("one_time_fees", true);
			} else {
				frm.toggle_display("one_time_fees", false);
			}
		})
	},

	async set_unit_price(frm) {
		if (frm._skip_pricing_fetch) {
			delete frm._skip_pricing_fetch;
			return;
		}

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
		// Only fixed-term contracts derive an end date from the type's duration. Open-ended
		// contracts must never inherit one, regardless of any value left on the contract type.
		if (frm.doc.contract_start_date && frm.doc.fixed_duration) {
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
			fields: ["name", "contract_type", "icon", "deposit"],
			order_by: "contract_type asc",
			limit_page_length: 0,
		});

		if (!contract_types?.length) {
			const dialog = new frappe.ui.Dialog({
				fields: [{ fieldtype: "HTML", fieldname: "content" }],
				size: "large",
			});
			dialog.header.hide();

			const body = document.createElement("div");
			body.className = "p-4 text-center py-5";
			body.innerHTML = `<p class="text-muted mb-3">${__("No contract type found")}</p>`;

			const create_btn = document.createElement("button");
			create_btn.className = "btn btn-primary btn-sm";
			create_btn.textContent = __("Create a Contract Type");
			create_btn.addEventListener("click", () => {
				dialog.hide();
				frappe.set_route("Form", "Booking Contract Type", "new");
			});

			body.appendChild(create_btn);
			dialog.get_field("content").wrapper.appendChild(body);
			dialog.show();
			return;
		}

		const PAGE_SIZE = 20;
		const options = contract_types.map((ct) => ({
			label: ct.contract_type,
			value: ct.name,
			icon: ct.icon || "file",
			deposit: ct.deposit,
		}));

		const steps = [
			{
				title: __("Select a contract type"),
				type: "options",
				fieldname: "contract_type",
				options: options,
				columns: 2,
				page_size: PAGE_SIZE,
			},
		];

		if (!frm.doc.customer) {
			steps.push({
				title: __("Select a customer"),
				type: "form",
				fields: [
					{
						fieldname: "customer",
						label: __("Customer"),
						fieldtype: "Link",
						options: "Customer",
						reqd: true,
						placeholder: __("Select a customer..."),
					},
				],
			});
		}

		steps.push({
			title: __("Pricing"),
			type: "form",
			fields: [
				{
					fieldname: "recurring_rate",
					label: __("Billing Rate"),
					fieldtype: "Currency",
				},
				{
					fieldname: "one_time_fees",
					label: __("One-time Fees"),
					fieldtype: "Currency",
				},
				{
					fieldname: "deposit",
					label: __("Security Deposit"),
					fieldtype: "Currency",
				},
			],
			onShow: async (stepData, controls) => {
				// Only pre-fill on first visit (values are all 0)
				const already_filled = flt(controls.recurring_rate.get_value())
					|| flt(controls.one_time_fees.get_value())
					|| flt(controls.deposit.get_value());
				if (already_filled) return;

				const customer = stepData.customer || frm.doc.customer;
				if (customer && stepData.contract_type) {
					const doc = Object.assign({}, frm.doc, {
						contract_type: stepData.contract_type,
						customer: customer,
					});
					const pricing = await frappe.xcall(
						"bookings.bookings.doctype.booking_contract.booking_contract.get_contract_pricing",
						{ doc },
					);
					if (pricing && !pricing.exc) {
						controls.recurring_rate.set_value(pricing.recurring_fee);
						controls.one_time_fees.set_value(pricing.one_time_fee);
						controls.deposit.set_value(pricing.deposit);
						return;
					}
				}

				// Fallback: use deposit from contract type if pricing API unavailable
				const selected = contract_types.find((ct) => ct.name === stepData.contract_type);
				if (selected?.deposit) {
					controls.deposit.set_value(selected.deposit);
				}
			},
		});

		new BookingContractWizard({
			dialog_title: __("Contract Creation Assistant"),
			size: "large",
			steps: steps,
			onComplete(data) {
				// The assistant already collected the pricing values, so flag the form to keep
				// the contract_type handler from refetching pricing or overwriting these fields
				// with the contract type's own defaults (issue #175).
				frm._skip_pricing_fetch = true;
				for (const field of ["contract_type", "customer", "recurring_rate", "one_time_fees", "deposit"]) {
					if (data[field] != null) frm.set_value(field, data[field]);
				}
			},
		});
	},

	setup_headline(frm) {
		if (frm.doc.contract_end_date) {
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline_alert(__("This contract is set to be terminated on {0}", [frappe.datetime.str_to_user(frm.doc.contract_end_date)]));
		}
	},
});


function update_total_recurring(frm) {
	const annex_total = (frm.doc.additional_items || []).reduce(
		(sum, row) => sum + flt(row.amount),
		0,
	);
	frm.set_value("total_recurring_amount", flt(frm.doc.recurring_rate) + annex_total);
}


frappe.ui.form.on("Booking Contract", {
	recurring_rate: update_total_recurring,
	additional_items_remove: update_total_recurring,
});


frappe.ui.form.on("Booking Contract Additional Item", {
	async item_code(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.item_code || !frm.doc.customer || !frm.doc.company) return;

		const r = await frappe.xcall(
			"bookings.bookings.doctype.booking_contract.booking_contract.get_additional_item_rate",
			{
				item_code: row.item_code,
				customer: frm.doc.customer,
				company: frm.doc.company,
			},
		);

		// Don't clobber a manually-entered rate with 0 when no price list is set.
		if (r) {
			frappe.model.set_value(cdt, cdn, "rate", r);
		} else if (!row.rate) {
			frappe.show_alert({
				message: __("No price list rate found for {0}. Please enter a rate manually.", [row.item_code]),
				indicator: "orange",
			});
		}
	},

	qty(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "amount", flt(row.qty) * flt(row.rate));
		update_total_recurring(frm);
	},

	rate(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "amount", flt(row.qty) * flt(row.rate));
		update_total_recurring(frm);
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


class BookingContractWizard extends frappe.ui.form.MultiStepOptionsDialog {
	createOptionsStep(stepConfig) {
		const columns = stepConfig.columns || 1;
		const pageSize = stepConfig.page_size || 0;
		const allOptions = stepConfig.options;
		let filteredOptions = allOptions;
		let currentPage = 0;

		const wrapper = document.createElement("div");
		wrapper.className = "w-100 mb-4";

		const searchInput = document.createElement("input");
		searchInput.type = "text";
		searchInput.className = "form-control mb-3";
		searchInput.placeholder = __("Search...");
		searchInput.addEventListener("input", () => {
			const query = searchInput.value.toLowerCase().trim();
			filteredOptions = query
				? allOptions.filter((o) => o.label.toLowerCase().includes(query))
				: allOptions;
			currentPage = 0;
			renderGrid();
		});
		wrapper.appendChild(searchInput);

		const gridWrapper = document.createElement("div");
		wrapper.appendChild(gridWrapper);

		const renderGrid = () => {
			gridWrapper.innerHTML = "";
			const totalPages = pageSize > 0 ? Math.ceil(filteredOptions.length / pageSize) : 1;

			const pageOptions = pageSize > 0
				? filteredOptions.slice(currentPage * pageSize, (currentPage + 1) * pageSize)
				: filteredOptions;

			if (!pageOptions.length) {
				gridWrapper.innerHTML = `<p class="text-muted text-center py-3">${__("No results")}</p>`;
				return;
			}

			const grid = document.createElement("div");
			grid.className = "w-100 d-flex flex-wrap gap-3";

			pageOptions.forEach((option) => {
				const optionBtn = document.createElement("button");
				const width = columns > 1
					? `calc(${100 / columns}% - ${((columns - 1) * 12) / columns}px)`
					: "100%";
				optionBtn.style.width = width;
				optionBtn.className =
					"d-flex align-items-start gap-3 rounded border p-3 text-start bg-white option-tile";
				optionBtn.innerHTML = `
					<div class="text-primary fs-4 d-flex align-items-center justify-content-center"
						style="width: 40px; height: 40px; background-color: #f1f5ff; border-radius: .375rem; flex-shrink: 0;">
						${frappe.utils.icon(option.icon || "file", "md")}
					</div>
					<div class="flex-grow-1">
						<div class="fw-semibold">${frappe.utils.escape_html(option.label)}</div>
						${option.description ? `<div class="text-muted small">${frappe.utils.escape_html(option.description)}</div>` : ""}
					</div>
				`;
				optionBtn.addEventListener("click", () => {
					this.stepData[stepConfig.fieldname] = option.value || option.label;
					if (option.action) option.action();
					this.getNextStepIndex() !== -1 ? this.nextStep() : this.finish();
				});
				grid.appendChild(optionBtn);
			});

			gridWrapper.appendChild(grid);

			if (totalPages > 1) {
				const pagination = document.createElement("div");
				pagination.className = "d-flex justify-content-center align-items-center gap-2 mt-3";

				const prevBtn = document.createElement("button");
				prevBtn.className = "btn btn-default btn-sm";
				prevBtn.textContent = __("Previous");
				prevBtn.disabled = currentPage === 0;
				prevBtn.addEventListener("click", () => {
					if (currentPage > 0) {
						currentPage--;
						renderGrid();
					}
				});

				const pageInfo = document.createElement("span");
				pageInfo.className = "text-muted small";
				pageInfo.textContent = __("Page {0} of {1}", [currentPage + 1, totalPages]);

				const nextBtn = document.createElement("button");
				nextBtn.className = "btn btn-default btn-sm";
				nextBtn.textContent = __("Next");
				nextBtn.disabled = currentPage === totalPages - 1;
				nextBtn.addEventListener("click", () => {
					if (currentPage < totalPages - 1) {
						currentPage++;
						renderGrid();
					}
				});

				pagination.appendChild(prevBtn);
				pagination.appendChild(pageInfo);
				pagination.appendChild(nextBtn);
				gridWrapper.appendChild(pagination);
			}
		};

		renderGrid();
		return wrapper;
	}

	renderCurrentStep() {
		super.renderCurrentStep();
		const stepConfig = this.getCurrentStepConfig();
		if (stepConfig.onShow && this.step_controls) {
			stepConfig.onShow(this.stepData, this.step_controls);
		}
	}
}