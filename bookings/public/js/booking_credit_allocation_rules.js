frappe.provide("bookings");

// Renders the allocation rules attached to a parent document (Booking Contract or
// Subscription) into its `booking_credits_html` field, with add / edit / delete actions.
// `link_field` is the Booking Credit Allocation Rule field pointing back at that parent,
// `start_date_field` the parent's own field a new rule starts from by default.
bookings.BookingCreditAllocationRuleTable = class {
	constructor({ frm, link_field, start_date_field }) {
		this.frm = frm;
		this.link_field = link_field;
		this.start_date_field = start_date_field;
	}

	async refresh() {
		await this.get_data();
		this.get_table_content();

		const wrapper = this.frm.get_field("booking_credits_html").wrapper;
		wrapper.innerHTML = "";
		wrapper.appendChild(this.content);

		if (this.frm.doc.docstatus == 0) {
			this.get_primary_action();

			const btn_container = document.createElement("div");
			btn_container.classList.add("my-2", "py-2");
			btn_container.append(this.primary_action);
			wrapper.appendChild(btn_container);
		}
	}

	async get_data() {
		this.data = await frappe.db.get_list("Booking Credit Allocation Rule", {
			filters: { [this.link_field]: this.frm.doc.name, docstatus: ["!=", 2] },
			fields: [
				"name",
				"docstatus",
				"recurrence",
				"expiration_days",
				"quantity",
				"booking_credit_type",
				"start_date",
			],
		});
	}

	get_table_content() {
		const container = document.createElement("div");
		container.classList.add("booking-credit-rules");

		this.data.forEach((row) => {
			const card = document.createElement("div");
			card.className = "card shadow-sm m-1";

			card.innerHTML = `
				<div class="info-item">
					${frappe.utils.icon("calendar", "sm")}
					<div>
						<div class="info-label">${__("Booking Credit Type")}</div>
						<div class="info-value">${frappe.utils.escape_html(row.booking_credit_type)}</div>
					</div>
				</div>

				<div class="info-item">
					${frappe.utils.icon("refresh", "sm")}
					<div>
						<div class="info-label">${__("Recurrence")}</div>
						<div class="info-value">${__(row.recurrence)}</div>
					</div>
				</div>

				<div class="info-item w-100">
					${frappe.utils.icon("today", "sm", null, null, "ml-0")}
					<div class="row w-100">
						<div class="col-12 col-sm-6">
							<div class="info-label">${__("Starts On")}</div>
							<div class="info-value">${frappe.datetime.str_to_user(row.start_date)}</div>
						</div>
						<div class="col-12 col-sm-6">
							<div class="info-label">${__("Expiration")}</div>
							<div class="info-value">${
								row.expiration_days
									? __("{0} days", [row.expiration_days])
									: __("None")
							}</div>
						</div>
					</div>
				</div>

				<div class="info-item">
					${frappe.utils.icon("quantity-1", "sm")}
					<div>
						<div class="info-label">${__("Allocated credits")}</div>
						<div class="info-value">${row.quantity}</div>
					</div>
				</div>
			`;

			card.appendChild(this.get_row_footer(row));

			container.appendChild(card);
		});

		const outerContainer = document.createElement("div");
		outerContainer.classList.add("my-4");

		if (this.data.length) {
			outerContainer.appendChild(container);
		} else {
			const emptyState = document.createElement("div");
			emptyState.classList.add("my-2", "py-2", "d-flex", "empty-pricing-table");
			const emptyStateText = document.createElement("div");
			emptyStateText.classList.add("m-auto", "empty-pricing-table-text");
			emptyStateText.textContent = __("No credit allocation rule yet");
			emptyState.appendChild(emptyStateText);
			outerContainer.appendChild(emptyState);
		}

		this.content = outerContainer;
	}

	get_row_footer(row) {
		const footer = document.createElement("div");
		footer.classList.add("flex", "align-items-center", "p-1");

		const open_link = document.createElement("a");
		open_link.classList.add("ml-auto", "btn-open", "no-decoration");
		open_link.href = frappe.utils.get_form_link("Booking Credit Allocation Rule", row.name);
		open_link.title = __("Open Link");
		open_link.innerHTML = frappe.utils.icon("arrow-up-right", "sm");
		footer.appendChild(open_link);

		if (this.frm.doc.docstatus != 0) {
			return footer;
		}

		// A submitted rule is immutable: it can only be cancelled, not edited in place.
		if (row.docstatus == 0) {
			const edit_button = document.createElement("div");
			edit_button.classList.add("ml-2", "pricing-table-row-edit");
			edit_button.innerHTML = frappe.utils.icon("es-line-edit");
			edit_button.addEventListener("click", () => this.add_edit_row(row));
			footer.appendChild(edit_button);
		}

		const delete_button = document.createElement("div");
		delete_button.classList.add("ml-2", "pricing-table-row-delete");
		delete_button.innerHTML = frappe.utils.icon("es-line-delete");
		delete_button.addEventListener("click", () => this.confirm_removal(row));
		footer.appendChild(delete_button);

		return footer;
	}

	// A submitted rule is cancelled rather than deleted, so say so: the credits it already
	// granted are kept, and the rule itself stays on record.
	confirm_removal(row) {
		const message =
			row.docstatus == 0
				? __("Delete the allocation rule {0}?", [row.name])
				: __(
						"Cancel the allocation rule {0}? It will stop allocating credits. The credits already granted are kept.",
						[row.name]
				  );

		frappe.confirm(message, () => {
			frappe
				.call({
					method: "bookings.bookings.doctype.booking_credit_allocation_rule.booking_credit_allocation_rule.delete_booking_credit_allocation_rule",
					args: { docname: row.name },
				})
				.then(() => this.refresh());
		});
	}

	get_primary_action() {
		this.primary_action = document.createElement("button");
		this.primary_action.textContent = __("Add a rule");
		this.primary_action.className = "btn btn-xs btn-secondary";
		this.primary_action.name = "bookings-new-rule";
		this.primary_action.onclick = () => this.add_edit_row();
	}

	async add_edit_row(row) {
		const doc = { value: {} };
		if (row) {
			await frappe.model.with_doc("Booking Credit Allocation Rule", row.name);
			Object.assign(
				doc.value,
				frappe.get_doc("Booking Credit Allocation Rule", row.name),
				row
			);
		} else {
			Object.assign(doc.value, {
				start_date: this.frm.doc[this.start_date_field],
				customer: this.frm.doc.customer,
				[this.link_field]: this.frm.doc.name,
			});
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
					default: doc.value?.quantity || 1,
				},
				{
					label: __("Booking Credit Type ?"),
					fieldname: "booking_credit_type",
					fieldtype: "Link",
					options: "Booking Credit Type",
					placeholder: __("Daily Coworking Pass"),
					reqd: 1,
					default: doc.value?.booking_credit_type,
				},
				{
					label: __("Recurrence ?"),
					fieldname: "recurrence",
					fieldtype: "Select",
					options: "Once\nEvery Day\nEvery Week\nEvery Month\nEvery 3 Months\nEvery Billing Period",
					placeholder: __("Every Month"),
					reqd: 1,
					default: doc.value?.recurrence,
				},
				{
					label: __("Expires after (Days) ?"),
					fieldname: "expiration_days",
					fieldtype: "Int",
					placeholder: "90",
					description: __("Leave empty if no expiration"),
					default: doc.value?.expiration_days,
				},
				{
					label: __("The allocation starts on ?"),
					fieldname: "start_date",
					fieldtype: "Date",
					default: doc.value?.start_date,
					reqd: 1,
				},
				{
					label: __("Customer"),
					fieldname: "customer",
					fieldtype: "Link",
					options: "Customer",
					default: doc.value?.customer,
					hidden: 1,
				},
				{
					label: __(frappe.unscrub(this.link_field)),
					fieldname: this.link_field,
					fieldtype: "Data",
					default: doc.value?.[this.link_field],
					hidden: 1,
				},
			],
			primary_action_label: __("Add this rule"),
			primary_action: () => {
				frappe
					.call({
						method: "bookings.bookings.doctype.booking_credit_allocation_rule.booking_credit_allocation_rule.create_update_booking_credit_allocation_rule",
						args: {
							data: dialog.get_values(),
							docname: doc.value?.name,
						},
					})
					.then(() => this.refresh());
				dialog.hide();
			},
		});
		dialog.show();
	}
};
