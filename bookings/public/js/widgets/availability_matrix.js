// Copyright (c) 2025, Dokos SAS and Contributors
// See license.txt

frappe.provide("bookings.ui");

bookings.ui.AvailabilityMatrix = class AvailabilityMatrix {
	constructor(opts) {
		Object.assign(this, opts);
		this.storage_key = "bookings_matrix_filter";
		this.selected_resources = this.load_filter();
		this.show();
	}

	show() {
		this.wrapper.innerHTML = `<div class="matrix-loading">${__("Loading")}...</div>`;
		this.fetch_data().then((data) => {
			this.data = data || {};
			this.render();
		});
	}

	fetch_data() {
		const today = frappe.datetime.get_today();
		return frappe.xcall(
			"bookings.bookings.api.widgets.get_availability_matrix_data",
			{ start: today }
		);
	}

	get_visible_resources() {
		const { resources } = this.data;
		if (!resources) return [];
		if (!this.selected_resources) return resources;
		return resources.filter((r) => this.selected_resources.has(r));
	}

	render() {
		this.wrapper.innerHTML = "";

		const container = document.createElement("div");
		container.className = "availability-matrix";

		const header = document.createElement("div");
		header.className = "matrix-header";
		header.innerHTML = `
			<span class="matrix-title">${__("Resource Availability")} <small class="text-muted">(${__("7 days")})</small></span>
			<span class="widget-filter-actions"></span>
		`;
		container.appendChild(header);

		const action_area = header.querySelector(".widget-filter-actions");
		this.render_filter_button(action_area);

		const { days, matrix } = this.data;
		const visible = this.get_visible_resources();

		if (!visible.length) {
			const msg = this.data.resources?.length ? __("All resources filtered out") : __("No resources found");
			container.innerHTML += `<div class="matrix-empty text-muted">${msg}</div>`;
			this.wrapper.appendChild(container);
			return;
		}

		// Build table
		const table = document.createElement("div");
		table.className = "matrix-table";

		// Header row with day names
		const header_row = document.createElement("div");
		header_row.className = "matrix-row matrix-row-header";
		header_row.innerHTML = `<span class="matrix-resource-label"></span>`;
		for (const day of days) {
			const d = new Date(day);
			const is_today = day === frappe.datetime.get_today();
			const day_name = d.toLocaleDateString(frappe.boot.lang || "en", { weekday: "short" });
			const day_num = d.getDate();
			header_row.innerHTML += `
				<span class="matrix-day-header ${is_today ? "matrix-today" : ""}">
					<span class="matrix-day-name">${day_name}</span>
					<span class="matrix-day-num">${day_num}</span>
				</span>
			`;
		}
		table.appendChild(header_row);

		// Resource rows
		for (const resource of visible) {
			const row = document.createElement("div");
			row.className = "matrix-row";

			const label = document.createElement("span");
			label.className = "matrix-resource-label";
			label.title = resource;
			label.textContent = resource;
			row.appendChild(label);

			for (const day of days) {
				const cell_data = (matrix[resource] || {})[day] || { booked: 0, capacity: 0 };
				const cell = document.createElement("span");
				cell.className = "matrix-cell";

				const { booked, capacity } = cell_data;
				const pct = capacity > 0 ? Math.round((booked / capacity) * 100) : 0;
				const fmt = (v) => v % 1 === 0 ? v : v.toFixed(1);
				const status = this.get_status(booked, capacity);
				cell.classList.add(`matrix-cell-${status}`);
				cell.title = `${resource} - ${frappe.datetime.str_to_user(day)}: ${fmt(booked)}/${fmt(capacity)} pers.-h (${pct}%)`;

				if (capacity > 0) {
					cell.innerHTML = `<span class="matrix-cell-text">${pct}%</span>`;
				} else {
					cell.innerHTML = `<span class="matrix-cell-text">-</span>`;
				}

				row.appendChild(cell);
			}

			table.appendChild(row);
		}

		container.appendChild(table);

		// Legend
		const legend = document.createElement("div");
		legend.className = "matrix-legend";
		legend.innerHTML = `
			<span class="matrix-legend-item"><span class="matrix-legend-dot matrix-cell-open"></span>${__("Open")}</span>
			<span class="matrix-legend-item"><span class="matrix-legend-dot matrix-cell-partial"></span>${__("Partial")}</span>
			<span class="matrix-legend-item"><span class="matrix-legend-dot matrix-cell-full"></span>${__("Full")}</span>
			<span class="matrix-legend-item"><span class="matrix-legend-dot matrix-cell-closed"></span>${__("Closed")}</span>
		`;
		container.appendChild(legend);

		this.wrapper.appendChild(container);
	}

	render_filter_button(action_area) {
		const { resources } = this.data;
		if (!resources?.length) return;

		const btn = document.createElement("div");
		btn.className = "filter-chart btn btn-xs pull-right";
		if (this.selected_resources) btn.classList.add("active");
		btn.innerHTML = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="rgb(56, 56, 56)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 20a1 1 0 0 0 .553.895l2 1A1 1 0 0 0 14 21v-7a2 2 0 0 1 .517-1.341L21.74 4.67A1 1 0 0 0 21 3H3a1 1 0 0 0-.742 1.67l7.225 7.989A2 2 0 0 1 10 14z"/></svg>`;
		btn.addEventListener("click", () => this.show_filter_dialog());
		action_area.appendChild(btn);
	}

	show_filter_dialog() {
		const all_labels = this.data.resources || [];
		const selected = this.selected_resources
			? all_labels.filter((l) => this.selected_resources.has(l))
			: all_labels;

		const d = new frappe.ui.Dialog({
			title: __("Filter Resources"),
			fields: [
				{
					fieldtype: "MultiCheck",
					fieldname: "resources",
					label: __("Resources"),
					columns: 1,
					options: all_labels.map((l) => ({ label: l, value: l, checked: selected.includes(l) })),
				},
			],
			primary_action_label: __("Apply"),
			primary_action: (values) => {
				const checked = values.resources || [];
				if (checked.length === 0 || checked.length === all_labels.length) {
					this.selected_resources = null;
				} else {
					this.selected_resources = new Set(checked);
				}
				this.save_filter();
				this.render();
				d.hide();
			},
		});
		d.show();
	}

	load_filter() {
		try {
			const stored = localStorage.getItem(this.storage_key);
			if (stored) return new Set(JSON.parse(stored));
		} catch {}
		return null;
	}

	save_filter() {
		if (this.selected_resources) {
			localStorage.setItem(this.storage_key, JSON.stringify([...this.selected_resources]));
		} else {
			localStorage.removeItem(this.storage_key);
		}
	}

	get_status(booked, capacity) {
		if (capacity === 0) return "closed";
		const pct = booked / capacity;
		if (pct >= 1) return "full";
		if (pct > 0) return "partial";
		return "open";
	}
};
