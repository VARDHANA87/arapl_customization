# Copyright (c) 2026, and contributors
# For license information, please see license.txt

"""Purchase Order Budget Report: "Purchase Order Budget Balance With Company Currency",
with every amount in company currency only.

Rows, filters and the reducing Balance Amount come from that report (same query and
get_budget_left), so the two always agree. Only the columns differ: the PO-currency
amounts are left out; the PO currency and its exchange rate stay as reference columns.
"""

from frappe import _

from arapl_customization.arapl_customization.report.purchase_order_budget_balance_with_company_currency import (
	purchase_order_budget_balance_with_company_currency as source,
)


def execute(filters=None):
	return get_columns(), source.get_data(filters or {})


def _currency(label, fieldname, width):
	return {
		"label": _(label),
		"fieldname": fieldname,
		"fieldtype": "Currency",
		"options": "company_currency",
		"width": width,
	}


def get_columns():
	return [
		{
			"label": _("Purchase Order"),
			"fieldname": "Purchase Orders",
			"fieldtype": "Link",
			"options": "Purchase Order",
			"width": 180,
		},
		{
			"label": _("Transaction Date"),
			"fieldname": "Transaction Dates",
			"fieldtype": "Date",
			"width": 120,
		},
		{
			"label": _("Budget Allocation"),
			"fieldname": "Budget Allocation",
			"fieldtype": "Data",
			"width": 150,
		},
		{"label": _("Department"), "fieldname": "Department", "fieldtype": "Data", "width": 140},
		{
			"label": _("Expense Account"),
			"fieldname": "Expense Account",
			"fieldtype": "Link",
			"options": "Account",
			"width": 200,
		},
		{
			"label": _("Project Code"),
			"fieldname": "Project Code",
			"fieldtype": "Link",
			"options": "Project",
			"width": 120,
		},
		{
			"label": _("PO Currency"),
			"fieldname": "currency",
			"fieldtype": "Link",
			"options": "Currency",
			"width": 90,
		},
		{
			"label": _("Exchange Rate"),
			"fieldname": "Exchange Rate",
			"fieldtype": "Float",
			"precision": 4,
			"width": 110,
		},
		_currency("Amount of Allocation", "Amount of Allocation (Company Currency)", 170),
		_currency("Expense Amount", "Expense Amount (Company Currency)", 170),
		_currency("Balance Amount", "Balance Amount", 170),
	]
