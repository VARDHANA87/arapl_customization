# Copyright (c) 2026, 8848digital and contributors
# For license information, please see license.txt

"""Revised Budget vs Actual (FR-17): one row per Budget Account line.

    original + increases - reductions = current budget
    current budget - used = available

"Committed" is what is booked but not yet in the GL (open POs and pending
Purchase MRs), as counted by the PO / MR budget check.
"""

import frappe
from frappe import _
from frappe.utils import flt

from arapl_customization.budget_control.availability import (
	fiscal_year_dates,
	get_actual,
	get_used,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	def cur(label, fieldname):
		return {"label": _(label), "fieldname": fieldname, "fieldtype": "Currency", "width": 130}

	return [
		{"label": _("Budget"), "fieldname": "budget", "fieldtype": "Link", "options": "Budget", "width": 170},
		{"label": _("Budget Against"), "fieldname": "budget_against", "fieldtype": "Data", "width": 110},
		{"label": _("Against"), "fieldname": "against_value", "fieldtype": "Data", "width": 150},
		{
			"label": _("Account"),
			"fieldname": "account",
			"fieldtype": "Link",
			"options": "Account",
			"width": 200,
		},
		cur("Original", "original_amount"),
		cur("Increases", "total_increase"),
		cur("Reductions", "total_reduction"),
		cur("Current Budget", "budget_amount"),
		cur("Actual", "actual_expense"),
		cur("Committed", "committed_amount"),
		cur("Available", "available_amount"),
		{"label": _("Used %"), "fieldname": "used_percent", "fieldtype": "Percent", "width": 90},
	]


def get_data(filters):
	budget_filters = {"company": filters.company, "fiscal_year": filters.fiscal_year, "docstatus": 1}
	if filters.get("budget"):
		budget_filters["name"] = filters.budget
	fy = fiscal_year_dates(filters.fiscal_year)

	data = []
	for name in frappe.get_list("Budget", filters=budget_filters, pluck="name", order_by="name"):
		b = frappe.get_doc("Budget", name)
		field = frappe.scrub(b.budget_against)
		for row in b.accounts:
			if filters.get("account") and row.account != filters.account:
				continue
			data.append(_line(b, field, row, fy))
	return data


def _line(b, field, row, fy):
	current = flt(row.budget_amount)
	increase = flt(row.get("custom_total_increase"))
	reduction = flt(row.get("custom_total_reduction"))
	line = frappe._dict(
		budget=b.name,
		company=b.company,
		budget_against=b.budget_against,
		budget_against_field=field,
		against_value=b.get(field),
		account=row.account,
		original_amount=current - increase + reduction,
		total_increase=increase,
		total_reduction=reduction,
		budget_amount=current,
	)
	actual = get_actual(line, fy)
	used = get_used(line, fy)
	line.update(
		actual_expense=actual,
		committed_amount=max(used - actual, 0),
		available_amount=current - used,
		used_percent=(used / current * 100) if current else 0,
	)
	return line
