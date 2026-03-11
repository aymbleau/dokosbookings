// Copyright (c) 2025, Dokos SAS and Contributors
// See license.txt

frappe.provide("bookings.ui");

bookings.ui.OccupancyGauges = class OccupancyGauges {
	constructor(opts) {
		Object.assign(this, opts);
		this.storage_key = "bookings_occupancy_filter";
		this.selected_resources = this.load_filter();
		this.show();
	}

	show() {
		this.wrapper.innerHTML = `<div class="occupancy-loading">${__("Loading")}...</div>`;
		this.fetch_data().then((data) => {
			this.data = data || [];
			this.render();
		});
	}

	fetch_data() {
		return frappe.xcall(
			"bookings.bookings.api.widgets.get_occupancy_data"
		);
	}

	get_visible_resources() {
		if (!this.selected_resources) return this.data;
		return this.data.filter((r) => this.selected_resources.has(r.label));
	}

	render() {
		this.wrapper.innerHTML = "";

		const container = document.createElement("div");
		container.className = "occupancy-gauges";

		const header = document.createElement("div");
		header.className = "occupancy-header";
		header.innerHTML = `
			<span class="occupancy-title">${__("Today's Occupancy")}</span>
			<span class="widget-filter-actions"></span>
		`;
		container.appendChild(header);

		const action_area = header.querySelector(".widget-filter-actions");
		this.render_filter_button(action_area);

		const visible = this.get_visible_resources();

		if (!visible.length) {
			const msg = this.data.length ? __("All resources filtered out") : __("No resources configured");
			container.innerHTML += `<div class="occupancy-empty text-muted">${msg}</div>`;
			this.wrapper.appendChild(container);
			return;
		}

		const grid = document.createElement("div");
		grid.className = "occupancy-grid";

		for (const resource of visible) {
			grid.appendChild(this.build_gauge(resource));
		}

		container.appendChild(grid);
		this.wrapper.appendChild(container);
	}

	render_filter_button(action_area) {
		if (!this.data.length) return;

		const btn = document.createElement("div");
		btn.className = "filter-chart btn btn-xs pull-right";
		if (this.selected_resources) btn.classList.add("active");
		btn.innerHTML = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="rgb(56, 56, 56)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 20a1 1 0 0 0 .553.895l2 1A1 1 0 0 0 14 21v-7a2 2 0 0 1 .517-1.341L21.74 4.67A1 1 0 0 0 21 3H3a1 1 0 0 0-.742 1.67l7.225 7.989A2 2 0 0 1 10 14z"/></svg>`;
		btn.addEventListener("click", () => this.show_filter_dialog());
		action_area.appendChild(btn);
	}

	show_filter_dialog() {
		const all_labels = this.data.map((r) => r.label);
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

	build_gauge(resource) {
		const { label, booked, capacity } = resource;
		const pct = capacity > 0 ? Math.round((booked / capacity) * 100) : 0;
		const color = this.get_color(pct);

		const gauge = document.createElement("div");
		gauge.className = "occupancy-gauge";
		gauge.innerHTML = `
			<div class="gauge-ring-wrapper">
				<svg viewBox="0 0 36 36" class="gauge-ring">
					<path class="gauge-bg"
						d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
						fill="none" stroke-width="3" />
					<path class="gauge-fill"
						d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
						fill="none" stroke-width="3"
						stroke-dasharray="${pct}, 100"
						style="stroke: ${color}" />
				</svg>
				<span class="gauge-pct">${pct}%</span>
			</div>
			<span class="gauge-label" title="${label}">${label}</span>
			<span class="gauge-detail">${this.format_hours(booked)}/${this.format_hours(capacity)} ${__("pers.-h")}</span>
		`;

		return gauge;
	}

	format_hours(val) {
		return val % 1 === 0 ? val : val.toFixed(1);
	}

	get_color(pct) {
		if (pct >= 90) return "var(--red-500, #e24c4c)";
		if (pct >= 70) return "var(--orange-500, #e8891c)";
		if (pct >= 40) return "var(--yellow-500, #ecad40)";
		return "var(--green-500, #29cd42)";
	}
};
