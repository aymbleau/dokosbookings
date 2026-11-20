// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.provide("bookings")

// Pricing fields the contract creation assistant collects itself. When the assistant drives
// creation it writes these onto the form directly, so the contract type's own defaults must
// not overwrite them — issue #175: a value entered in the assistant was wiped because the
// contract type had none and the async field copy below reset it to 0.
const WIZARD_PRICING_FIELDS = ["recurring_rate", "one_time_fees"];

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

			if (!frm.is_new()) {
				if (!frm.booking_credit_allocation_rules) {
					frm.booking_credit_allocation_rules = new bookings.BookingCreditAllocationRuleTable({
						frm: frm,
						link_field: "booking_contract",
						start_date_field: "contract_start_date",
					})
				}
				frm.booking_credit_allocation_rules.refresh()
			}
		})

		frm.trigger("setup_headline");
		frm.trigger("render_deposits");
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
		}
	},

	render_deposits(frm) {
		const wrapper = frm.get_field("deposits_html").$wrapper;
		if (frm.is_new()) {
			wrapper.html(`<p class="text-muted">${__("Save the contract to add deposits")}</p>`);
			return;
		}

		const escape = frappe.utils.escape_html;
		const deposits = frm.doc.__onload?.deposits || [];
		const currency = erpnext.get_currency(frm.doc.company);
		const can_add =
			frm.doc.docstatus < 2
			&& frm.doc.status !== "Terminated"
			&& frappe.model.can_create("Booking Deposit");
		const add_button = can_add
			? `<div class="mt-3">${frappe.ui.button.html({ label: __("Add deposit"), icon: "plus", size: "sm", css_class: "btn-add-deposit" })}</div>`
			: "";
		const can_delete = frappe.model.can_delete("Booking Deposit");
		const can_pay = frappe.model.can_submit("Journal Entry");
		// A deposit charged on an order is paid with its invoice, so only the others are paid from here
		const card_action = (deposit, status) => {
			const action =
				status === "Paid" ? ["close", __("Close")]
				: status === "Requested" && !deposit.sales_order ? ["record_payment", __("Record Payment")]
				: null;
			return action && can_pay
				? `<div class="mt-2">${frappe.ui.button.html({ label: action[1], size: "sm", css_class: "btn-deposit-entry", attrs: { "data-method": action[0] } })}</div>`
				: "";
		};
		const status_themes = {
			Draft: "red",
			Requested: "amber",
			Paid: "green",
			Refunded: "gray",
			"Partially Retained": "violet",
			Retained: "violet",
		};
		// The invoice whose payment settles the deposit, or its order until it is invoiced
		const charged_on = (deposit) => {
			const [doctype, name] = deposit.sales_invoice
				? ["Sales Invoice", deposit.sales_invoice]
				: ["Sales Order", deposit.sales_order];
			return name
				? `<div class="deposit-charged-on text-sm text-ink-gray-5">${__("Charged on {0}", [frappe.utils.get_form_link(doctype, name, true)])}</div>`
				: "";
		};

		const cards = deposits.map((deposit) => {
			const status = deposit.docstatus === 0 ? "Draft" : deposit.status;
			// Only drafts are deleted, and only while the contract text that prints them can still change
			const delete_button = deposit.docstatus === 0 && frm.doc.docstatus === 0 && can_delete
				? frappe.ui.button.html({ icon: "x", variant: "ghost", size: "sm", title: __("Delete"), css_class: "card-menu-btn btn-delete-deposit" })
				: "";
			return `<div class="address-box deposit-card" data-name="${escape(deposit.name)}" role="button">
				${delete_button}
				<div class="box-header" style="display: flex; align-items: center; justify-content: flex-start; flex-wrap: wrap; gap: var(--margin-xs);">
					<span style="display: inline-flex;">${frappe.utils.icon(deposit.icon || "wallet", "sm")}</span>
					<span class="text-base-semibold text-ink-gray-8">${escape(deposit.deposit_type || __("Security Deposit"))}</span>
					${frappe.ui.badge.html({ label: __(status), theme: status_themes[status] || "gray", size: "sm" })}
				</div>
				<div class="text-ink-gray-7">${format_currency(deposit.amount, currency)}</div>
				<div class="box-subtitle text-sm text-ink-gray-5">${frappe.datetime.str_to_user(deposit.posting_date)}</div>
				${charged_on(deposit)}
				${card_action(deposit, status)}
			</div>`;
		});

		wrapper.html(
			deposits.length
				? `<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 280px)); gap: var(--margin-sm);">
						${cards.join("")}
					</div>
					${add_button}
					<div class="text-ink-gray-7 mt-3">${__("Deposit Held")}: ${format_currency(frm.doc.deposit, currency)}</div>`
				: frappe.ui.empty_state.html({
					icon: "wallet",
					title: __("No deposits added yet"),
					actions: can_add ? [{ label: __("Add deposit"), icon: "plus", css_class: "btn-add-deposit" }] : [],
				})
		);

		wrapper.find(".deposit-card").on("click", (event) => {
			// A "Charged on" link is left to the router, which opens it in the desk
			if (event.target.closest("a")) return;
			frappe.set_route("Form", "Booking Deposit", event.currentTarget.dataset.name);
		});
		wrapper.find(".btn-deposit-entry").on("click", (event) => {
			event.stopPropagation();
			const name = event.currentTarget.closest(".deposit-card").dataset.name;
			const { method } = event.currentTarget.dataset;
			const title = event.currentTarget.innerText.trim();
			const deposit = deposits.find((d) => d.name === name);
			frappe.require("bookings.bundle.js", () =>
				method === "close"
					? bookings.ui.prompt_deposit_close(name, deposit.amount, () => frm.reload_doc())
					: bookings.ui.prompt_deposit_entry(name, method, title, () => frm.reload_doc())
			);
		});
		wrapper.find(".btn-delete-deposit").on("click", (event) => {
			event.stopPropagation();
			const name = event.currentTarget.closest(".deposit-card").dataset.name;
			frappe.confirm(__("Delete this deposit?"), async () => {
				await frappe.xcall("frappe.client.delete", { doctype: "Booking Deposit", name });
				frm.reload_doc();
			});
		});
		const open_deposit_panel = () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Please save the contract before adding a deposit"));
				return;
			}
			add_deposit_dialog(frm);
		};
		wrapper.find(".btn-add-deposit").on("click", open_deposit_panel);
		if (can_add) {
			frm.page.add_action_item(__("Add deposit"), open_deposit_panel);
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
				},
				{
					fieldname: 'prorate_last_invoice',
					label: __('Prorate last invoice'),
					fieldtype: 'Check'
				}
			],
			function(data) {
				frappe.call({
					method: "terminate_contract",
					doc: frm.doc,
					args: {
						termination_date: data.termination_date,
						prorate_last_invoice: data.prorate_last_invoice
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

	cancel_termination(frm) {
		frappe.confirm(
			__("Cancel the termination scheduled on {0}? The contract will resume its original term.", [frappe.datetime.str_to_user(frm.doc.contract_end_date)]),
			() => {
				frappe.call({
					method: "cancel_termination",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Termination cancelled"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			}
		)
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
		// Not copied as an amendment: the fields marked no_copy, such as the one-time fees already
		// billed on the first order, must not be billed again on the amendment's order (#213)
		frm.copy_doc(onload);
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

			if (frm.doc.termination_requested) {
				frm.page.add_action_item(__('Cancel termination'), () => {
					frm.trigger("cancel_termination")
				})
			} else {
				frm.page.add_action_item(__('Terminate contract'), () => {
					frm.trigger("terminate_contract")
				})
			}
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
			fields: ["name", "contract_type", "icon", "one_time_billing_item"],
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
			],
			onShow: async (stepData, controls) => {
				const has_one_time_billing_item = Boolean(
					contract_types.find((ct) => ct.name === stepData.contract_type)?.one_time_billing_item,
				);
				// Hide the container, not the control: a hidden control's get_value() is undefined,
				// so the dialog would fall back to the raw formatted input text.
				controls.one_time_fees.$wrapper.parent().toggle(has_one_time_billing_item);
				if (!has_one_time_billing_item) controls.one_time_fees.set_value(0);

				// Only pre-fill on first visit (values are all 0)
				const already_filled = flt(controls.recurring_rate.get_value())
					|| flt(controls.one_time_fees.get_value());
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
					}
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
				for (const field of ["contract_type", "customer", "recurring_rate", "one_time_fees"]) {
					if (data[field] != null) frm.set_value(field, data[field]);
				}
			},
		});
	},

	setup_headline(frm) {
		const messages = [];
		// The subscription and its documents stay linked to the original contract after an
		// amendment: say where they are, as they are listed on both contracts (#189)
		if (frm.doc.docstatus == 1 && frm.doc.amended_contract) {
			messages.push(__("This contract amends {0}. Its subscription, sales orders and invoices are linked to the original contract and listed in Connections.", [frappe.utils.get_form_link("Booking Contract", frm.doc.amended_contract, true)]));
		}
		const current_amendment = frm.doc.__onload?.current_amendment;
		if (frm.doc.status == "Amended" && current_amendment) {
			messages.push(__("This contract was replaced by the amendment {0}. The subscription, sales orders and invoices listed here also apply to the amendment.", [frappe.utils.get_form_link("Booking Contract", current_amendment, true)]));
		}
		if (frm.doc.contract_end_date) {
			messages.push(__("This contract is set to be terminated on {0}", [frappe.datetime.str_to_user(frm.doc.contract_end_date)]));
		}
		if (messages.length) {
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline_alert(messages.join("<br>"));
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


const add_deposit_dialog = (frm) => {
	// A draft contract's deposits are charged on its first invoice, not paid on their own
	const is_draft = frm.doc.docstatus === 0;
	const dialog = new frappe.ui.Dialog({
		title: __("Add deposit"),
		fields: [
			{
				fieldtype: "Link",
				fieldname: "deposit_type",
				label: __("Deposit Type"),
				options: "Booking Deposit Type",
				reqd: 1,
				onchange: async () => {
					const deposit_type = dialog.get_value("deposit_type");
					if (!deposit_type) return;
					const { message } = await frappe.db.get_value("Booking Deposit Type", deposit_type, "default_amount");
					dialog.set_value("amount", message?.default_amount || 0);
				},
			},
			{ fieldtype: "Currency", fieldname: "amount", label: __("Amount"), reqd: 1 },
			{ fieldtype: "Int", fieldname: "count", label: __("Number of Deposits"), default: 1, reqd: 1 },
			{
				fieldtype: "Link",
				fieldname: "mode_of_payment",
				label: __("Mode of Payment"),
				options: "Mode of Payment",
				get_query: () => ({ filters: { enabled: 1 } }),
				description: __("Leave empty to record the payment later from each deposit"),
				hidden: is_draft || !frappe.model.can_submit("Journal Entry"),
			},
			{
				fieldtype: "Date",
				fieldname: "posting_date",
				label: __("Date"),
				default: frappe.datetime.nowdate(),
				reqd: !is_draft,
				hidden: is_draft,
			},
		],
		primary_action_label: __("Add deposit"),
		primary_action: (values) => {
			const add = () =>
				frm.call("add_deposits", values).then(() => {
					dialog.hide();
					frappe.show_alert({ message: __("Deposit added"), indicator: "green" });
					frm.reload_doc();
				});
			if (!values.mode_of_payment) return add();

			frappe.confirm(
				__(
					"{0} deposit(s) of {1} will be submitted and marked as paid on {2}. Each one posts a journal entry from {3} to the booking deposit account.",
					[
						cint(values.count),
						format_currency(values.amount, erpnext.get_currency(frm.doc.company)),
						frappe.datetime.str_to_user(values.posting_date),
						frappe.utils.escape_html(__(values.mode_of_payment)),
					]
				),
				add
			);
		},
	});
	dialog.show();
};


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