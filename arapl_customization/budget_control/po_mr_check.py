"""Leave the Purchase Order / Material Request budget stop to ARAPL's own check.

Why
---
ERPNext's budget check on PO and MR submit (erpnext.accounts.doctype.budget.budget)
adds two things up:

    actual expense  = GL Entries on the account / budget dimension
    ordered amount  = open PO lines, (amount - billed_amt)

With "Enable Provisional Accounting for Non Stock Items" on the company, a Purchase
Receipt of a non-stock item already books the expense in the GL, but only a Purchase
Invoice moves billed_amt. A PO line that is received but not yet invoiced is counted
twice (e.g. BD-2026-00108: Rs 33,99,970 of receipts counted twice, so PO-26-27-00369 was
stopped as exceeding the budget by Rs 14,95,315 when Rs 19,04,655 was still left).

ARAPL's own check (arapl_customization.budget_check, on while Accounts Settings >
"Enable PO Budget Validation" is ticked) already enforces the 100% cap on PO and MR
submit, and counts every PO line once. So while it is on, ERPNext's PO / MR actions on
each Budget are set to "Ignore" (standard Budget fields; ERPNext's code is not changed).

What stays with ERPNext
-----------------------
"Action if Annual / Accumulated Monthly Budget Exceeded" for actual expenses (Purchase
Invoice, Journal Entry, ...) is not touched: that check counts GL Entries only, with no
ordered amount, so it has no double count.

"Applicable on Purchase Order / Material Request" stay as they are: ARAPL's check uses
them to pick which Budgets apply.
"""

import frappe
from frappe import _

TOGGLE_DOCTYPE = "Accounts Settings"
TOGGLE_FIELD = "custom_enable_po_budget_validation"

PO_MR_ACTION_FIELDS = (
	"action_if_annual_budget_exceeded_on_po",
	"action_if_accumulated_monthly_budget_exceeded_on_po",
	"action_if_annual_budget_exceeded_on_mr",
	"action_if_accumulated_monthly_budget_exceeded_on_mr",
)

IGNORE = "Ignore"


def arapl_check_enabled():
	return bool(frappe.db.get_single_value(TOGGLE_DOCTYPE, TOGGLE_FIELD))


def set_po_mr_actions_to_ignore(doc, method=None):
	"""Budget validate / before_update_after_submit."""
	if not arapl_check_enabled():
		return

	changed = [f for f in PO_MR_ACTION_FIELDS if doc.get(f) and doc.get(f) != IGNORE]
	for field in PO_MR_ACTION_FIELDS:
		doc.set(field, IGNORE)

	if changed:
		frappe.msgprint(
			_(
				"The Purchase Order and Material Request budget actions were set to Ignore: "
				"ARAPL's own budget check (Accounts Settings > Enable PO Budget Validation) "
				"stops a PO or MR that goes over 100% of this Budget."
			),
			indicator="blue",
			alert=True,
		)


def apply_to_existing_budgets():
	"""Set the PO / MR actions to Ignore on every draft and submitted Budget.

	Returns the names of the Budgets changed. Each one gets a comment so the change shows
	in its timeline.
	"""
	budget = frappe.qb.DocType("Budget")
	not_ignore = None
	for field in PO_MR_ACTION_FIELDS:
		cond = budget[field].isnull() | (budget[field] != IGNORE)
		not_ignore = cond if not_ignore is None else (not_ignore | cond)

	rows = (
		frappe.qb.from_(budget)
		.select(budget.name, *[budget[f] for f in PO_MR_ACTION_FIELDS])
		.where((budget.docstatus < 2) & not_ignore)
		.run(as_dict=True)
	)

	for row in rows:
		frappe.db.set_value(
			"Budget",
			row.name,
			{f: IGNORE for f in PO_MR_ACTION_FIELDS},
			update_modified=False,
		)
		before = ", ".join(f"{f}: {row.get(f) or '-'}" for f in PO_MR_ACTION_FIELDS)
		frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Info",
				"reference_doctype": "Budget",
				"reference_name": row.name,
				"content": _(
					"PO / MR budget actions set to Ignore: ARAPL's own budget check stops a PO "
					"or MR over 100% of the Budget. Before: {0}"
				).format(before),
			}
		).insert(ignore_permissions=True)

	return [row.name for row in rows]


def on_accounts_settings_update(doc, method=None):
	"""Accounts Settings on_update: follow the ARAPL check being switched on or off."""
	if not doc.has_value_changed(TOGGLE_FIELD):
		return

	if doc.get(TOGGLE_FIELD):
		changed = apply_to_existing_budgets()
		if changed:
			frappe.msgprint(
				_("PO / MR budget actions set to Ignore on {0} Budget(s).").format(len(changed)),
				alert=True,
			)
	else:
		frappe.msgprint(
			_(
				"ARAPL's PO / MR budget check is now off. Budgets still have their Purchase "
				"Order / Material Request actions on Ignore, so nothing stops a PO or MR over "
				"budget until you set those actions back to Stop or Warn."
			),
			title=_("PO / MR budget not checked"),
			indicator="orange",
		)
