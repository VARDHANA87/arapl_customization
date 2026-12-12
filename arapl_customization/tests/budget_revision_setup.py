"""Test data for test_budget_revision: a company, fiscal year, users and budgets.

Everything is created by the tests themselves, so they run on any site with
ERPNext (no ARAPL data needed). Names start with "_BRT" so they are easy to spot.
"""

import frappe
from frappe.model.workflow import apply_workflow
from frappe.utils import add_days, getdate, nowdate

COMPANY = "_BRT Budget Test Company"
ABBR = "BRT"
ACCT_A = f"Marketing Expenses - {ABBR}"
ACCT_B = f"Office Rent - {ABBR}"
ACCT_C = f"Travel Expenses - {ABBR}"
CASH = f"Cash - {ABBR}"

REQUESTER = "brt.requester@example.com"
CONTROLLER = "brt.controller@example.com"
APPROVER = "brt.approver@example.com"
CFO = "brt.cfo@example.com"

USERS = {
	REQUESTER: ["Budget Requester"],
	CONTROLLER: ["Budget Controller"],
	APPROVER: ["Budget Approver"],
	CFO: ["Budget Approver", "Accounts Manager"],
}


def make_company():
	if not frappe.db.exists("Company", COMPANY):
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": COMPANY,
				"abbr": ABBR,
				"country": "India",
				"default_currency": "INR",
				"chart_of_accounts": "Standard",
			}
		).insert(ignore_permissions=True)
	return COMPANY


def make_fiscal_year():
	today = getdate(nowdate())
	start = getdate(f"{today.year if today.month >= 4 else today.year - 1}-04-01")
	existing = frappe.db.get_value(
		"Fiscal Year",
		{"year_start_date": ["<=", today], "year_end_date": [">=", today], "disabled": 0},
		"name",
	)
	if existing:
		return existing
	return (
		frappe.get_doc(
			{
				"doctype": "Fiscal Year",
				"year": f"_BRT {start.year}",
				"year_start_date": start,
				"year_end_date": add_days(frappe.utils.add_years(start, 1), -1),
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def make_users():
	for email, roles in USERS.items():
		if frappe.db.exists("User", email):
			continue
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}
		)
		user.insert(ignore_permissions=True)
		user.add_roles(*roles)


def make_cost_center():
	parent = frappe.db.get_value("Cost Center", {"company": COMPANY, "is_group": 1}, "name")
	return (
		frappe.get_doc(
			{
				"doctype": "Cost Center",
				"cost_center_name": f"_BRT {frappe.generate_hash(length=6)}",
				"parent_cost_center": parent,
				"company": COMPANY,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def make_budget(fiscal_year, amounts, action="Stop"):
	"""A submitted Budget on a new cost center. amounts = {account: budget_amount}."""
	budget = frappe.get_doc(
		{
			"doctype": "Budget",
			"budget_against": "Cost Center",
			"company": COMPANY,
			"cost_center": make_cost_center(),
			"fiscal_year": fiscal_year,
			"applicable_on_booking_actual_expenses": 1,
			"action_if_annual_budget_exceeded": action,
			"action_if_accumulated_monthly_budget_exceeded": "Ignore",
			"accounts": [{"account": a, "budget_amount": v} for a, v in amounts.items()],
		}
	)
	budget.insert(ignore_permissions=True)
	budget.submit()
	return budget


def book_expense(budget, account, amount):
	"""A Journal Entry: debit the expense account on the budget's cost center, credit cash."""
	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"company": COMPANY,
			"posting_date": nowdate(),
			"accounts": [
				{
					"account": account,
					"debit_in_account_currency": amount,
					"cost_center": budget.cost_center,
				},
				{
					"account": CASH,
					"credit_in_account_currency": amount,
					"cost_center": budget.cost_center,
				},
			],
		}
	)
	je.insert(ignore_permissions=True)
	je.submit()
	return je


def make_revision(fiscal_year, revision_type, lines, user=REQUESTER):
	"""lines = [(direction, budget, account, amount)]. Saved as a draft by `user`."""
	frappe.set_user(user)
	try:
		doc = frappe.get_doc(
			{
				"doctype": "Budget Revision",
				"company": COMPANY,
				"fiscal_year": fiscal_year,
				"revision_type": revision_type,
				"reason": "Test",
				"lines": [
					{"direction": d, "budget": b.name, "account": a, "amount": amt} for d, b, a, amt in lines
				],
			}
		)
		doc.insert()
		return doc
	finally:
		frappe.set_user("Administrator")


def run_workflow(doc, *steps):
	"""steps = (user, action) pairs, e.g. (REQUESTER, "Send for Review")."""
	for user, action in steps:
		frappe.set_user(user)
		try:
			doc = apply_workflow(frappe.get_doc(doc.doctype, doc.name), action)
		finally:
			frappe.set_user("Administrator")
	return frappe.get_doc(doc.doctype, doc.name)


def approve(doc, approver=APPROVER):
	return run_workflow(
		doc,
		(REQUESTER, "Send for Review"),
		(CONTROLLER, "Verify"),
		(approver, "Approve"),
	)


def budget_row(budget, account):
	return frappe.db.get_value(
		"Budget Account",
		{"parent": budget.name, "account": account},
		["budget_amount", "custom_original_amount", "custom_total_increase", "custom_total_reduction"],
		as_dict=True,
	)


def make_purchase_order(budget, account, amount):
	"""A submitted PO line on the budget's cost center: committed, not yet in the GL."""
	for doctype, values in (
		("UOM", {"uom_name": "Nos"}),
		("Item Group", {"item_group_name": "All Item Groups", "is_group": 1}),
		("Supplier Group", {"supplier_group_name": "_BRT Suppliers"}),
	):
		if not frappe.db.exists(doctype, next(iter(values.values()))):
			frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True)
	if not frappe.db.exists("Item", "_BRT Service"):
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "_BRT Service",
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)
	if not frappe.db.exists("Supplier", "_BRT Supplier"):
		frappe.get_doc(
			{
				"doctype": "Supplier",
				"supplier_name": "_BRT Supplier",
				"supplier_group": "_BRT Suppliers",
				"default_currency": "INR",
			}
		).insert(ignore_permissions=True)
	po = frappe.get_doc(
		{
			"doctype": "Purchase Order",
			"company": COMPANY,
			"supplier": "_BRT Supplier",
			"currency": "INR",
			"conversion_rate": 1,
			"transaction_date": nowdate(),
			"schedule_date": nowdate(),
			"items": [
				{
					"item_code": "_BRT Service",
					"qty": 1,
					"rate": amount,
					"schedule_date": nowdate(),
					"expense_account": account,
					"cost_center": budget.cost_center,
				}
			],
		}
	)
	po.insert(ignore_permissions=True)
	po.submit()
	return po
