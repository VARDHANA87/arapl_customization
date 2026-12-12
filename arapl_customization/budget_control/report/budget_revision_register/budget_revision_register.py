# Copyright (c) 2026, 8848digital and contributors
# For license information, please see license.txt

"""Budget Revision Register (FR-16): every revision line, one row each."""

import frappe
from frappe import _

STATUS_DOCSTATUS = {"Draft": 0, "Submitted": 1, "Cancelled": 2}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{
			"label": _("Budget Revision"),
			"fieldname": "revision",
			"fieldtype": "Link",
			"options": "Budget Revision",
			"width": 160,
		},
		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": _("Type"), "fieldname": "revision_type", "fieldtype": "Data", "width": 90},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 120},
		{"label": _("Budget"), "fieldname": "budget", "fieldtype": "Link", "options": "Budget", "width": 170},
		{"label": _("Budget Against"), "fieldname": "budget_against", "fieldtype": "Data", "width": 120},
		{"label": _("Against"), "fieldname": "against_value", "fieldtype": "Data", "width": 150},
		{
			"label": _("Account"),
			"fieldname": "account",
			"fieldtype": "Link",
			"options": "Account",
			"width": 200,
		},
		{"label": _("Direction"), "fieldname": "direction", "fieldtype": "Data", "width": 80},
		{"label": _("Change"), "fieldname": "change", "fieldtype": "Currency", "width": 130},
		{"label": _("Budget Before"), "fieldname": "current_budget", "fieldtype": "Currency", "width": 130},
		{"label": _("Reason"), "fieldname": "reason", "fieldtype": "Small Text", "width": 220},
		{
			"label": _("Requested By"),
			"fieldname": "owner",
			"fieldtype": "Link",
			"options": "User",
			"width": 150,
		},
	]


def get_data(filters):
	rev = frappe.qb.DocType("Budget Revision")
	line = frappe.qb.DocType("Budget Revision Line")
	query = (
		frappe.qb.from_(rev)
		.join(line)
		.on((line.parent == rev.name) & (line.parenttype == "Budget Revision"))
		.select(
			rev.name.as_("revision"),
			rev.posting_date,
			rev.revision_type,
			rev.docstatus,
			rev.workflow_state,
			rev.reason,
			rev.owner,
			line.budget,
			line.budget_against,
			line.against_value,
			line.account,
			line.direction,
			line.amount,
			line.current_budget,
		)
		.where(rev.company == filters.company)
		.orderby(rev.posting_date, order=frappe.qb.desc)
		.orderby(rev.name, order=frappe.qb.desc)
		.orderby(line.idx)
	)
	for field in ("fiscal_year", "revision_type"):
		if filters.get(field):
			query = query.where(rev[field] == filters.get(field))
	for field in ("budget", "account", "against_value"):
		if filters.get(field):
			query = query.where(line[field] == filters.get(field))
	if filters.get("status") in STATUS_DOCSTATUS:
		query = query.where(rev.docstatus == STATUS_DOCSTATUS[filters.status])
	if filters.get("from_date"):
		query = query.where(rev.posting_date >= filters.from_date)
	if filters.get("to_date"):
		query = query.where(rev.posting_date <= filters.to_date)

	rows = query.run(as_dict=True)
	allowed = set(frappe.get_list("Budget Revision", filters={"company": filters.company}, pluck="name"))
	data = []
	for r in rows:
		if r.revision not in allowed:
			continue
		r.change = r.amount if r.direction == "To" else -r.amount
		r.status = r.workflow_state or ("Draft", "Submitted", "Cancelled")[r.docstatus]
		data.append(r)
	return data
