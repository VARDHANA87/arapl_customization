/* global get_expense_account */
frappe.ui.form.on("Purchase Order", {
	onload(frm) {
		arapl_keep_mr_rate.setup(frm);
	},
	refresh(frm) {
		arapl_keep_mr_rate.setup(frm);
	},
});

frappe.ui.form.on("Purchase Order Item", {
	budget_allocation: function (frm, cdt, cdn) {
		get_expense_account(frm, cdt, cdn);
	},
});

/*
 * Keep the Material Request rate on Purchase Order rows created from a Material Request.
 *
 * ERPNext re-applies the Buying Price List (on supplier / price list / UOM / qty changes)
 * and overwrites the rate mapped from the MR with the Item Price. For MR-linked rows we
 * swap the fetched price list rate for the MR rate before ERPNext applies it, so every
 * downstream calculation (rate, discount, margin) starts from the MR rate.
 * Rows without an MR, or whose UOM differs from the MR UOM, are left untouched, and the
 * user can still type a different rate by hand.
 */
window.arapl_keep_mr_rate = {
	setup(frm) {
		frm.__arapl_mr_rates = frm.__arapl_mr_rates || {};
		this.capture_mapped_rates(frm);
		this.load_rates(frm);
		this.patch_controller(frm);
	},

	// A freshly mapped (unsaved) PO still carries the MR rate on each row; capture it
	// synchronously, before ERPNext's onload_post_render applies the price list.
	capture_mapped_rates(frm) {
		if (!frm.doc.__islocal) return;
		(frm.doc.items || []).forEach((row) => {
			if (row.material_request_item && row.rate && !frm.__arapl_mr_rates[row.name]) {
				frm.__arapl_mr_rates[row.name] = { rate: row.rate, uom: row.uom };
			}
		});
	},

	// For saved drafts, read the MR rates from the server.
	load_rates(frm) {
		if (frm.doc.__islocal || frm.doc.docstatus !== 0) return;
		const pending = (frm.doc.items || []).filter(
			(row) => row.material_request_item && !frm.__arapl_mr_rates[row.name]
		);
		if (!pending.length) return;

		frappe.call({
			method: "arapl_customization.mr_rate.get_mr_item_rates",
			args: { mr_items: pending.map((row) => row.material_request_item) },
			callback(r) {
				const rates = r.message || {};
				pending.forEach((row) => {
					if (rates[row.material_request_item]) {
						frm.__arapl_mr_rates[row.name] = rates[row.material_request_item];
					}
				});
			},
		});
	},

	patch_controller(frm) {
		const cscript = frm.cscript;
		if (!cscript || cscript.__arapl_mr_rate_patched || !cscript._set_values_for_item_list) return;

		const original = cscript._set_values_for_item_list;
		cscript._set_values_for_item_list = function (children) {
			if (this.frm && this.frm.doctype === "Purchase Order" && this.frm.doc.docstatus === 0) {
				arapl_keep_mr_rate.use_mr_rate(this.frm, children);
			}
			return original.call(this, children);
		};
		cscript.__arapl_mr_rate_patched = true;
	},

	// Replace the price list rate fetched for MR-linked rows with the MR rate.
	use_mr_rate(frm, children) {
		const mr_rates = frm.__arapl_mr_rates || {};
		(children || []).forEach((child) => {
			const mr = mr_rates[child.name];
			if (!mr || !("price_list_rate" in child)) return;

			const row = locals[child.doctype] && locals[child.doctype][child.name];
			if (!row || !row.material_request_item || row.uom !== mr.uom) return;

			child.price_list_rate = mr.rate;
			if ("rate" in child) child.rate = mr.rate;
		});
	},
};
