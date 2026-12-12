// Copyright (c) 2026, 8848digital and contributors
// For license information, please see license.txt

const DIRECTION_FOR_TYPE = { Increase: "To", Reduce: "From" };
const DETAILS_METHOD = "arapl_customization.budget_control.availability.get_line_details";

frappe.ui.form.on("Budget Revision", {
	setup(frm) {
		frm.set_query("budget", "lines", () => ({
			filters: {
				docstatus: 1,
				company: frm.doc.company,
				fiscal_year: frm.doc.fiscal_year,
			},
		}));
		frm.set_query("account", "lines", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			if (row.direction === "From") {
				// Only accounts already on the chosen budget can give budget away
				return {
					query: "arapl_customization.budget_control.availability.get_budget_accounts",
					filters: { budget: row.budget },
				};
			}
			return {
				filters: {
					company: frm.doc.company,
					is_group: 0,
					report_type: "Profit and Loss",
				},
			};
		});
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.lines?.length) {
			frm.add_custom_button(__("Refresh Available Amounts"), () => {
				frm.doc.lines.forEach((row) => fetch_line_details(frm, row));
			});
		}
	},

	revision_type(frm) {
		const direction = DIRECTION_FOR_TYPE[frm.doc.revision_type];
		if (direction) {
			(frm.doc.lines || []).forEach((row) => {
				frappe.model.set_value(row.doctype, row.name, "direction", direction);
			});
		}
	},
});

frappe.ui.form.on("Budget Revision Line", {
	lines_add(frm, cdt, cdn) {
		const direction = DIRECTION_FOR_TYPE[frm.doc.revision_type];
		if (direction) {
			frappe.model.set_value(cdt, cdn, "direction", direction);
		}
	},

	budget(frm, cdt, cdn) {
		fetch_line_details(frm, locals[cdt][cdn]);
	},

	account(frm, cdt, cdn) {
		fetch_line_details(frm, locals[cdt][cdn]);
	},

	amount(frm) {
		set_totals(frm);
	},

	direction(frm) {
		set_totals(frm);
	},

	lines_remove(frm) {
		set_totals(frm);
	},
});

function fetch_line_details(frm, row) {
	if (!row.budget) {
		return;
	}
	frappe.call({
		method: DETAILS_METHOD,
		args: { budget: row.budget, account: row.account || null },
		callback(r) {
			const d = r.message || {};
			const values = {
				budget_against: d.budget_against,
				against_value: d.against_value,
			};
			if (row.account) {
				Object.assign(values, {
					current_budget: d.budget_amount,
					actual_expense: d.actual_expense,
					committed_amount: d.committed_amount,
					available_amount: d.available_amount,
				});
			}
			Object.entries(values).forEach(([field, value]) => {
				frappe.model.set_value(row.doctype, row.name, field, value);
			});
		},
	});
}

function set_totals(frm) {
	let increase = 0;
	let reduction = 0;
	(frm.doc.lines || []).forEach((row) => {
		if (row.direction === "To") {
			increase += flt(row.amount);
		} else if (row.direction === "From") {
			reduction += flt(row.amount);
		}
	});
	frm.set_value("total_increase", increase);
	frm.set_value("total_reduction", reduction);
}
