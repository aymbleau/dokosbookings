frappe.provide("bookings");

bookings.LinkedResourcesEditor = class LinkedResourcesEditor {
	constructor(frm) {
		this.frm = frm;
		this._wrapper = null;
		this._resourceCache = null;
		this.hideStandardTable();
	}

	trigger() {
		this._resourceCache = null;
		this.renderTable();
	}

	get wrapper() {
		return (this._wrapper ??= this.makeWrapper());
	}

	makeWrapper() {
		const stdTable = this.frm?.fields_dict.linked_resources?.wrapper;
		if (stdTable) {
			const div = document.createElement("div");
			stdTable.before(div);
			return div;
		}
	}

	hideStandardTable() {
		if (this.frm?.fields_dict.linked_resources) {
			this.frm.fields_dict.linked_resources.wrapper.style.display = "none";
		}
	}

	async fetchResources() {
		if (!this._resourceCache) {
			const list = await frappe.db.get_list("Booking Resource", {
				filters: { disabled: 0 },
				fields: ["name", "label", "image"],
				limit: 0,
			});
			this._resourceCache = new Map(list.map((r) => [r.name, r]));
		}
		return this._resourceCache;
	}

	async renderTable() {
		if (!this.wrapper) return;
		this.wrapper.innerHTML = "";

		const resources = await this.fetchResources();

		const container = document.createElement("div");
		container.classList.add("frappe-control", "linked-resources-editor");

		const desc = document.createElement("p");
		desc.className = "text-muted text-small mb-3";
		desc.textContent = __("When this resource is booked, child bookings will be automatically created for each linked resource.");
		container.append(desc);

		const row = document.createElement("div");
		row.className = "row g-2";
		container.append(row);

		const linked = this.frm.doc.linked_resources || [];

		if (linked.length === 0 && !this.frm.has_perm("write")) {
			const empty = document.createElement("div");
			empty.className = "col-12";
			empty.innerHTML = `
				<div class="linked-resources-empty">
					${__("No linked resources")}
				</div>
			`;
			row.append(empty);
		} else {
			for (const childRow of linked) {
				const resourceData = resources.get(childRow.booking_resource) || {
					name: childRow.booking_resource,
					label: childRow.booking_resource,
					image: null,
				};
				const card = new LinkedResourceCard(childRow, resourceData, this);
				row.append(card.render());
			}

			if (this.frm.has_perm("write")) {
				const addCol = document.createElement("div");
				addCol.className = "col-12 col-md-6 col-lg-4 mb-3 d-flex align-items-center";

				const addBtn = document.createElement("button");
				addBtn.className = "btn btn-xs btn-default";
				addBtn.innerHTML = `${frappe.utils.icon("es-line-add", "xs")} ${__("Add a resource")}`;
				addBtn.addEventListener("click", () => this.addResource());

				addCol.append(addBtn);
				row.append(addCol);
			}
		}

		this.wrapper.append(container);
	}

	addResource() {
		const excluded = this.getExcludedResources();

		frappe.prompt(
			[
				{
					fieldname: "booking_resource",
					label: __("Booking Resource"),
					fieldtype: "Link",
					options: "Booking Resource",
					reqd: 1,
					get_query: () => ({
						filters: {
							disabled: 0,
							name: ["not in", excluded],
						},
					}),
				},
				{
					fieldname: "qty",
					label: __("Quantity"),
					fieldtype: "Int",
					reqd: 1,
					default: 1,
				},
			],
			(values) => {
				this.frm.add_child("linked_resources", values);
				this.frm.refresh_field("linked_resources");
				this.frm.dirty();
				this.trigger();
			},
			__("Add a linked resource"),
			__("Save")
		);
	}

	editResource(row) {
		const excluded = this.getExcludedResources(row.booking_resource);

		frappe.prompt(
			[
				{
					fieldname: "booking_resource",
					label: __("Booking Resource"),
					fieldtype: "Link",
					options: "Booking Resource",
					reqd: 1,
					default: row.booking_resource,
					get_query: () => ({
						filters: {
							disabled: 0,
							name: ["not in", excluded],
						},
					}),
				},
				{
					fieldname: "qty",
					label: __("Quantity"),
					fieldtype: "Int",
					reqd: 1,
					default: row.qty,
				},
			],
			(values) => {
				Object.keys(values).forEach((key) => {
					frappe.model.set_value(row.doctype, row.name, key, values[key]);
				});
				this.frm.refresh_field("linked_resources");
				this.frm.dirty();
				this.trigger();
			},
			__("Edit linked resource"),
			__("Save")
		);
	}

	deleteResource(row) {
		frappe.model.clear_doc(row.doctype, row.name);
		this.frm.refresh_field("linked_resources");
		this.frm.dirty();
		this.trigger();
	}

	getExcludedResources(allowName) {
		const excluded = [this.frm.doc.name];
		for (const r of this.frm.doc.linked_resources || []) {
			if (r.booking_resource && r.booking_resource !== allowName) {
				excluded.push(r.booking_resource);
			}
		}
		return excluded;
	}
};

class LinkedResourceCard {
	constructor(row, resourceData, editor) {
		this.row = row;
		this.resourceData = resourceData;
		this.editor = editor;
	}

	render() {
		const col = document.createElement("div");
		col.className = "col-12 col-md-6 col-lg-4 mb-3";

		const name = frappe.utils.escape_html(this.resourceData.label || this.resourceData.name);
		const qty = this.row.qty || 1;

		const imageSection = this.resourceData.image
			? `<img src="${this.resourceData.image}" alt="${name}"
				class="linked-resource-thumb" />`
			: `<span class="linked-resource-thumb linked-resource-initials">${name.charAt(0)}</span>`;

		const qtyText = qty > 1
			? `<span class="text-muted">&times;${qty}</span>`
			: "";

		const canWrite = this.editor.frm.has_perm("write");
		const deleteBtn = canWrite
			? `<button class="btn btn-link btn-sm icon-btn linked-resource-delete" title="${__("Remove")}">
				${frappe.utils.icon("es-line-close", "sm")}
			</button>`
			: "";

		col.innerHTML = `
			<div class="frappe-card linked-resource-card position-relative h-100"
				${canWrite ? 'style="cursor: pointer;"' : ""}>
				${deleteBtn}
				<div class="card-body d-flex align-items-center p-3">
					${imageSection}
					<div class="text-truncate" style="min-width:0; font-size: var(--text-sm);">
						${name} ${qtyText}
					</div>
				</div>
			</div>
		`;

		if (canWrite) {
			const deleteEl = col.querySelector(".linked-resource-delete");
			if (deleteEl) {
				deleteEl.addEventListener("click", (e) => {
					e.stopPropagation();
					this.editor.deleteResource(this.row);
				});
			}

			col.querySelector(".linked-resource-card").addEventListener("click", () => {
				this.editor.editResource(this.row);
			});
		}

		return col;
	}
}
