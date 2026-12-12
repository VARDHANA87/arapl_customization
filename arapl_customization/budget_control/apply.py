"""Write a submitted (or cancelled) Budget Revision into the Budget Account rows.

The Budget itself stays submitted the whole time: only Budget Account.budget_amount
and the three custom fields below change, so ERPNext's own budget checks and the
PO / MR check in budget_check.py see the new amount straight away.

    custom_original_amount   amount before the first revision
    custom_total_increase    sum of submitted To lines on this row
    custom_total_reduction   sum of submitted From lines on this row

Everything runs inside the submit / cancel request's transaction, so either every
line is written or (on any error) none is.
"""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money

from arapl_customization import budget_check
from arapl_customization.budget_control.availability import (
	fiscal_year_dates,
	get_budget_line,
	get_used,
	lock_budget_rows,
)

TO = "To"
FROM = "From"
TOLERANCE = 0.005


def apply_revision(doc, cancel=False):
	"""on_submit: cancel=False. on_cancel: cancel=True (every change is reversed)."""
	lock_budget_rows([d.budget for d in doc.lines])
	db = budget_check._fresh_db()
	try:
		changes = [_apply_line(doc, d, cancel, db) for d in doc.lines]
	finally:
		if db is not frappe.db:
			db.close()

	for budget in dict.fromkeys(d.budget for d in doc.lines):
		_add_budget_comment(doc, budget, [c for c in changes if c[0] == budget], cancel)
		frappe.clear_document_cache("Budget", budget)


def _apply_line(doc, d, cancel, db):
	line = get_budget_line(d.budget, d.account)
	amount = flt(d.amount)
	sign = -1 if cancel else 1
	delta = amount * sign if d.direction == TO else -amount * sign
	new_amount = line.budget_amount + delta

	if delta < 0:
		# Never take a line below what it has already used
		used = get_used(line, fiscal_year_dates(line.fiscal_year), db)
		if new_amount < used - TOLERANCE:
			frappe.throw(
				_(
					"Row {0}: {1} on {2} cannot go down by {3}. Budget {4}, already used {5}, "
					"so at most {6} can be taken off."
				).format(
					d.idx,
					frappe.bold(d.account),
					frappe.bold(d.budget),
					_money(doc, amount),
					_money(doc, line.budget_amount),
					_money(doc, used),
					_money(doc, max(line.budget_amount - used, 0)),
				),
				title=_("Not enough budget available"),
			)

	row_name = line.row_name or _add_account_row(d.budget, d.account)
	values = {
		"budget_amount": new_amount,
		"custom_original_amount": line.original_amount,
	}
	if d.direction == TO:
		values["custom_total_increase"] = line.total_increase + amount * sign
	else:
		values["custom_total_reduction"] = line.total_reduction + amount * sign
	frappe.db.set_value("Budget Account", row_name, values)
	return (d.budget, d.account, line.budget_amount, new_amount)


def _add_account_row(budget, account):
	"""A To line on an account the Budget does not have yet gets a new row (FR-10)."""
	parent = frappe.get_doc("Budget", budget)
	row = parent.append("accounts", {"account": account, "budget_amount": 0})
	row.docstatus = parent.docstatus
	row.db_insert()
	return row.name


def _add_budget_comment(doc, budget, changes, cancel):
	what = _("Cancelled Budget Revision") if cancel else _("Budget Revision")
	lines = "".join(
		f"<li>{frappe.bold(acc)}: {_money(doc, old)} &rarr; {_money(doc, new)}</li>"
		for _b, acc, old, new in changes
	)
	frappe.get_doc("Budget", budget).add_comment(
		"Info",
		f"{what} {frappe.utils.get_link_to_form(doc.doctype, doc.name)}"
		f" ({_(doc.revision_type)})<ul>{lines}</ul>",
	)


def _money(doc, value):
	currency = frappe.get_cached_value("Company", doc.company, "default_currency")
	return fmt_money(value, currency=currency)
