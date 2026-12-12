/* global get_expense_account, arapl_keep_mr_rate */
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
 *
 * MR rates are cached per Material Request Item. Rows can arrive by MR > Create > Purchase
 * Order, by Get Items From > Material Request, or on a saved draft; any MR item not yet in
 * the cache is fetched (synchronously) just before the price list is applied.
 */
window.arapl_keep_mr_rate = {
	setup(frm) {
		frm.__arapl_mr_rates = frm.__arapl_mr_rates || {};
		this.load_rates(frm);
		this.patch_controller(frm);
	},

	// Prefetch MR rates for the rows already on the form, so later price list
	// applications rarely need the synchronous fallback.
	load_rates(frm) {
		if (frm.doc.docstatus !== 0) return;
		const missing = this.missing_mr_items(frm, frm.doc.items || []);
		if (!missing.length) return;

		frappe.call({
			method: "arapl_customization.mr_rate.get_mr_item_rates",
			args: { mr_items: missing },
			callback(r) {
				Object.assign(frm.__arapl_mr_rates, r.message || {});
			},
		});
	},

	missing_mr_items(frm, rows) {
		const cache = frm.__arapl_mr_rates || {};
		const names = rows
			.map((row) => row.material_request_item)
			.filter((name) => name && !(name in cache));
		return [...new Set(names)];
	},

	// Blocking fetch, used only inside the price list callback where we cannot wait.
	ensure_rates_sync(frm, rows) {
		const missing = this.missing_mr_items(frm, rows);
		if (!missing.length) return;

		frappe.call({
			method: "arapl_customization.mr_rate.get_mr_item_rates",
			args: { mr_items: missing },
			async: false,
			callback(r) {
				const rates = r.message || {};
				// cache misses too (as null) so an MR item without a rate is not refetched
				missing.forEach((name) => {
					frm.__arapl_mr_rates[name] = rates[name] || null;
				});
			},
		});
	},

	patch_controller(frm) {
		const cscript = frm.cscript;
		if (!cscript || cscript.__arapl_mr_rate_patched || !cscript._set_values_for_item_list)
			return;

		const original = cscript._set_values_for_item_list;
		cscript._set_values_for_item_list = function (children) {
			if (
				this.frm &&
				this.frm.doctype === "Purchase Order" &&
				this.frm.doc.docstatus === 0
			) {
				arapl_keep_mr_rate.use_mr_rate(this.frm, children);
			}
			return original.call(this, children);
		};
		cscript.__arapl_mr_rate_patched = true;
	},

	// Replace the price list rate fetched for MR-linked rows with the MR rate.
	use_mr_rate(frm, children) {
		frm.__arapl_mr_rates = frm.__arapl_mr_rates || {};
		const rows = (children || [])
			.filter((child) => "price_list_rate" in child)
			.map((child) => ({
				child,
				row: locals[child.doctype] && locals[child.doctype][child.name],
			}))
			.filter(({ row }) => row && row.material_request_item);
		if (!rows.length) return;

		this.ensure_rates_sync(
			frm,
			rows.map(({ row }) => row)
		);

		rows.forEach(({ child, row }) => {
			const mr = frm.__arapl_mr_rates[row.material_request_item];
			if (!mr || row.uom !== mr.uom) return;

			child.price_list_rate = mr.rate;
			if ("rate" in child) child.rate = mr.rate;
		});
	},
};
