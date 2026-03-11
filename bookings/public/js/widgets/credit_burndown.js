// Copyright (c) 2025, Dokos SAS and Contributors
// See license.txt

frappe.provide("bookings.ui");

bookings.ui.CreditBurndown = class CreditBurndown {
	constructor(opts) {
		Object.assign(this, opts);
		this.days = opts.days || 30;
		this.show();
	}

	show() {
		this.wrapper.innerHTML = `<div class="burndown-loading">${__("Loading")}...</div>`;
		this.fetch_data().then((data) => {
			this.data = data || [];
			this.render();
		});
	}

	fetch_data() {
		return frappe.xcall(
			"bookings.bookings.api.widgets.get_credit_burndown_data",
			{ days: this.days }
		);
	}

	render() {
		this.wrapper.innerHTML = "";

		const container = document.createElement("div");
		container.className = "credit-burndown";

		const header = document.createElement("div");
		header.className = "burndown-header";
		header.innerHTML = `<span class="burndown-title">${__("Credit Consumption")} <small class="text-muted">(${__("{0} days", [this.days])})</small></span>`;
		container.appendChild(header);

		if (!this.data.length) {
			container.innerHTML += `<div class="burndown-empty text-muted">${__("No credit types configured")}</div>`;
			this.wrapper.appendChild(container);
			return;
		}

		const grid = document.createElement("div");
		grid.className = "burndown-grid";

		for (const credit_type of this.data) {
			grid.appendChild(this.build_sparkline(credit_type));
		}

		container.appendChild(grid);
		this.wrapper.appendChild(container);
	}

	build_sparkline(credit_type) {
		const { label, series, total_available, projected_depletion_days } = credit_type;

		const card = document.createElement("div");
		card.className = "burndown-card";

		const max_val = Math.max(1, ...series.map((p) => p.balance));
		const min_val = Math.min(...series.map((p) => p.balance));
		const current_balance = series.length ? series[series.length - 1].balance : 0;
		const start_balance = series.length ? series[0].balance : 0;
		const delta = start_balance > 0 ? Math.round(((current_balance - start_balance) / start_balance) * 100) : 0;

		// Build SVG sparkline
		const width = 200;
		const height = 50;
		const padding = 2;
		const points = series.map((p, i) => {
			const x = padding + (i / Math.max(1, series.length - 1)) * (width - 2 * padding);
			const y = padding + (1 - (p.balance - min_val) / Math.max(1, max_val - min_val)) * (height - 2 * padding);
			return `${x},${y}`;
		});

		const line_points = points.join(" ");
		// Area fill: close the path at the bottom
		const area_points = `${padding},${height - padding} ${line_points} ${width - padding},${height - padding}`;

		const depletion_text = projected_depletion_days !== null
			? projected_depletion_days <= 0
				? __("Depleted")
				: __("{0}d left (est.)", [projected_depletion_days])
			: __("Stable");

		const depletion_class = projected_depletion_days !== null && projected_depletion_days <= 14
			? "burndown-depletion-warning"
			: "burndown-depletion-ok";

		card.innerHTML = `
			<div class="burndown-card-header">
				<span class="burndown-label">${label}</span>
				<span class="burndown-balance">${current_balance} / ${total_available}</span>
			</div>
			<svg class="burndown-sparkline" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none">
				<polygon class="sparkline-area" points="${area_points}" />
				<polyline class="sparkline-line" points="${line_points}" fill="none" />
			</svg>
			<div class="burndown-card-footer">
				<span class="burndown-delta ${delta < 0 ? "delta-down" : "delta-stable"}">${delta < 0 ? delta + "%" : (delta === 0 ? __("No change") : "+" + delta + "%")}</span>
				<span class="${depletion_class}">${depletion_text}</span>
			</div>
		`;

		return card;
	}
};
