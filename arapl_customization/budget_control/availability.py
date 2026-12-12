"""How much of a budget line is still free to reduce or transfer.

A budget line is one Budget Account row: (Budget, expense account).

    used      = what the PO / MR budget check (arapl_customization.budget_check)
                counts as booked: submitted POs, pending Purchase MRs and spend
                that did not come through a PO. With "Count open orders" off in
                Budget Control Settings, only actual GL spend is counted.
    available = current budget_amount - used

Using the same "used" as the PO / MR check means a revision can never free up
budget that a Purchase Order has already taken.
"""

import frappe
from frappe import _
from frappe.utils import flt

from arapl_customization import budget_check


def get_budget_line(budget, account):
	"""The Budget Account row for (budget, account) plus what it is set against.

	Returns a dict even when the account is not on the budget yet (row_name None,
	amounts 0), so a Transfer / Increase can add a new account line.
	"""
	# Not cached: revisions change Budget Account rows directly in the database
	b = frappe.get_doc("Budget", budget)
	field = frappe.scrub(b.budget_against)
	row = next((r for r in b.accounts if r.account == account), None)
	current = flt(row.budget_amount) if row else 0
	increase = flt(row.get("custom_total_increase")) if row else 0
	reduction = flt(row.get("custom_total_reduction")) if row else 0
	return frappe._dict(
		name=b.name,
		docstatus=b.docstatus,
		company=b.company,
		fiscal_year=b.fiscal_year,
		budget_against=b.budget_against,
		budget_against_field=field,
		against_value=b.get(field),
		account=account,
		row_name=row.name if row else None,
		budget_amount=current,
		total_increase=increase,
		total_reduction=reduction,
		# Before the first revision, original = current
		original_amount=current - increase + reduction,
	)


def fiscal_year_dates(fiscal_year):
	return frappe.get_cached_value(
		"Fiscal Year", fiscal_year, ["name", "year_start_date", "year_end_date"], as_dict=True
	)


def include_committed():
	return bool(frappe.db.get_single_value("Budget Control Settings", "include_committed"))


def get_actual(line, fy, db=None):
	"""GL spend on the account for this budget's dimension value in the fiscal year."""
	db = db or frappe.db
	if not line.against_value:
		return 0
	return flt(
		db.sql(
			f"""
			select coalesce(sum(debit - credit), 0) from `tabGL Entry`
			where is_cancelled = 0 and company = %(company)s and account = %(account)s
				and `{line.budget_against_field}` = %(value)s
				and posting_date between %(from)s and %(to)s
			""",
			{
				"company": line.company,
				"account": line.account,
				"value": line.against_value,
				"from": fy.year_start_date,
				"to": fy.year_end_date,
			},
		)[0][0]
	)


def get_used(line, fy, db=None):
	"""What the budget line has already used (see module docstring)."""
	if not line.against_value:
		return 0
	if not include_committed():
		return get_actual(line, fy, db)
	# budget_check adds pending Purchase MRs only for a Material Request, so
	# pretend to be one (with no name, so nothing is excluded as "this document")
	stub = frappe._dict(doctype="Material Request", company=line.company, name="")
	return flt(budget_check._get_used_amount(stub, line, fy, db))


def get_availability(budget, account, db=None):
	line = get_budget_line(budget, account)
	fy = fiscal_year_dates(line.fiscal_year)
	actual = get_actual(line, fy, db)
	used = get_used(line, fy, db)
	line.update(
		actual_expense=actual,
		committed_amount=max(used - actual, 0),
		used_amount=used,
		available_amount=line.budget_amount - used,
	)
	return line


@frappe.whitelist()
def get_line_details(budget: str, account: str | None = None):
	"""Called from the Budget Revision form when a line's budget or account changes."""
	frappe.has_permission("Budget", "read", budget, throw=True)
	if not account:
		line = get_budget_line(budget, None)
		return {
			"budget_against": line.budget_against,
			"against_value": line.against_value,
			"company": line.company,
			"fiscal_year": line.fiscal_year,
		}
	d = get_availability(budget, account)
	return {
		k: d[k]
		for k in (
			"budget_against",
			"against_value",
			"company",
			"fiscal_year",
			"budget_amount",
			"actual_expense",
			"committed_amount",
			"available_amount",
		)
	}


@frappe.whitelist()
def get_budget_accounts(
	doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict | str | None
):
	"""Account search for a From line: only accounts already on the chosen budget."""
	filters = frappe.parse_json(filters) or {}
	budget = filters.get("budget")
	if not budget:
		return []
	frappe.has_permission("Budget", "read", budget, throw=True)
	return frappe.get_all(
		"Budget Account",
		filters={"parent": budget, "parenttype": "Budget", "account": ["like", f"%{txt}%"]},
		fields=["account", "budget_amount"],
		limit_start=start,
		limit_page_length=page_len,
		as_list=True,
		ignore_permissions=True,
	)


def lock_budget_rows(budget_names):
	"""Lock the Budget Account rows so two revisions / POs cannot race on one budget."""
	if budget_names:
		budget_check._lock_budgets(sorted(set(budget_names)))
