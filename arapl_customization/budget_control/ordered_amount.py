"""Unbilled Purchase Order amount for ERPNext's budget check, without counting receipts twice.

ERPNext's budget check (erpnext.accounts.doctype.budget.budget.compare_expense_with_budget)
adds two things up:

    actual expense  = GL Entries on the account / budget dimension
    ordered amount  = get_ordered_amount(): open PO lines, (amount - billed_amt)

With "Enable Provisional Accounting for Non Stock Items" on the company, a Purchase Receipt
of a non-stock item already books the expense in the GL. Only a Purchase Invoice moves
billed_amt, so a PO line that is received but not yet invoiced was counted in full twice:
once as actual expense (the receipt) and again as unbilled order.
(e.g. BD-2026-00108: Rs 33,99,970 of receipts counted twice, so PO-26-27-00369 was stopped
as "exceeding" the budget by Rs 14,95,315 when it still had Rs 19,04,655 left.)

Here a PO line counts as unbilled only for what is not already in the GL:

    unbilled = amount - max(billed, provisionally received)          (company currency)

where "provisionally received" is the receipt value booked to the expense account, i.e.
submitted Purchase Receipt Items of this PO line with a provisional expense account
(returns subtract). An invoice made against a receipt reverses the receipt's provisional
entry, so the line's expense is in the GL once, as the larger of the two.

Lines received without provisional accounting (stock items, or the company setting off)
are unchanged: their receipt books no expense on this account.
"""

import frappe
from frappe.query_builder import Criterion
from frappe.query_builder.functions import Sum
from frappe.utils import flt


def get_ordered_amount(params):
	child = frappe.qb.DocType("Purchase Order Item")
	parent = frappe.qb.DocType("Purchase Order")

	# the same Purchase Order lines ERPNext's own get_ordered_amount picks
	conditions = [
		parent.docstatus == 1,
		child.amount > child.billed_amt,
		parent.status != "Closed",
		child.expense_account == params.expense_account,
	]

	budget_against_field = params.get("budget_against_field")
	if budget_against_field and params.get(budget_against_field):
		conditions.append(child[budget_against_field] == params.get(budget_against_field))

	if params.get("fiscal_year"):
		start_date, end_date = frappe.get_cached_value(
			"Fiscal Year", params.get("fiscal_year"), ["year_start_date", "year_end_date"]
		)
		conditions.append(parent.transaction_date[str(start_date) : str(end_date)])

	lines = (
		frappe.qb.from_(child)
		.join(parent)
		.on(parent.name == child.parent)
		.select(child.name, child.amount, child.billed_amt, parent.conversion_rate)
		.where(Criterion.all(conditions))
		.run(as_dict=True)
	)
	if not lines:
		return 0

	received = _provisionally_received(params.expense_account, [line.name for line in lines])

	total = 0
	for line in lines:
		rate = flt(line.conversion_rate) or 1
		in_gl = max(flt(line.billed_amt) * rate, received.get(line.name, 0))
		total += max(flt(line.amount) * rate - in_gl, 0)
	return total


def _provisionally_received(expense_account, po_items):
	"""{Purchase Order Item: company-currency value its submitted Purchase Receipts booked to
	expense_account through provisional accounting}."""
	pri = frappe.qb.DocType("Purchase Receipt Item")
	pr = frappe.qb.DocType("Purchase Receipt")
	rows = (
		frappe.qb.from_(pri)
		.join(pr)
		.on(pr.name == pri.parent)
		.select(pri.purchase_order_item, Sum(pri.base_net_amount).as_("amount"))
		.where(
			(pr.docstatus == 1)
			& pri.purchase_order_item.isin(po_items)
			& (pri.expense_account == expense_account)
			& pri.provisional_expense_account.isnotnull()
			& (pri.provisional_expense_account != "")
		)
		.groupby(pri.purchase_order_item)
		.run(as_dict=True)
	)
	return {r.purchase_order_item: flt(r.amount) for r in rows}


def apply_patch():
	"""Point ERPNext's budget check at get_ordered_amount above. compare_expense_with_budget
	looks the function up in its own module, so replacing the module attribute is enough."""
	from erpnext.accounts.doctype.budget import budget

	budget.get_ordered_amount = get_ordered_amount
