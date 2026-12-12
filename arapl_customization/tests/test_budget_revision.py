"""Tests for Budget Revision (budget_control): increase, reduce, transfer, approvals.

Run on a dev / test site (all data is created by the tests):
    bench --site <site> set-config allow_tests true
    bench --site <site> run-tests --module arapl_customization.tests.test_budget_revision
"""

import frappe
from erpnext.accounts.doctype.budget.budget import BudgetError
from frappe.tests.utils import FrappeTestCase

from arapl_customization.budget_control import availability
from arapl_customization.budget_control.report.budget_revision_register import (
	budget_revision_register,
)
from arapl_customization.budget_control.report.revised_budget_vs_actual import (
	revised_budget_vs_actual,
)
from arapl_customization.tests import budget_revision_setup as s


class TestBudgetRevision(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		s.make_company()
		cls.fy = s.make_fiscal_year()
		s.make_users()
		# Approver emails attach a PDF of the revision; not what these tests check
		frappe.db.set_value("Workflow", "Budget Revision Approval", "send_email_alert", 0)
		frappe.clear_cache(doctype="Budget Revision")

	def setUp(self):
		frappe.set_user("Administrator")
		settings = frappe.get_single("Budget Control Settings")
		settings.update({"include_committed": 1, "block_budget_cancel": 1, "max_increase_percent": 0})
		settings.set("approval_levels", [])
		settings.save()

	def test_increase_raises_budget_and_unblocks_spend(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})
		frappe.db.savepoint("over_budget")
		self.assertRaises(BudgetError, s.book_expense, budget, s.ACCT_A, 120000)
		# The refused entry's GL rows were written before the check: undo them
		frappe.db.rollback(save_point="over_budget")

		rev = s.approve(s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 50000)]))
		self.assertEqual(rev.docstatus, 1)
		self.assertEqual(rev.workflow_state, "Approved")

		row = s.budget_row(budget, s.ACCT_A)
		self.assertEqual(row.budget_amount, 150000)
		self.assertEqual(row.custom_original_amount, 100000)
		self.assertEqual(row.custom_total_increase, 50000)
		s.book_expense(budget, s.ACCT_A, 120000)  # now within budget
		self.assertEqual(frappe.db.get_value("Budget", budget.name, "docstatus"), 1)

	def test_transfer_moves_amount_and_budget_stays_submitted(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000, s.ACCT_B: 50000})
		rev = s.make_revision(
			self.fy,
			"Transfer",
			[("From", budget, s.ACCT_A, 20000), ("To", budget, s.ACCT_B, 20000)],
		)
		self.assertEqual(rev.lines[0].available_amount, 100000)
		s.approve(rev)

		self.assertEqual(s.budget_row(budget, s.ACCT_A).budget_amount, 80000)
		self.assertEqual(s.budget_row(budget, s.ACCT_A).custom_total_reduction, 20000)
		self.assertEqual(s.budget_row(budget, s.ACCT_B).budget_amount, 70000)
		self.assertEqual(frappe.db.get_value("Budget", budget.name, "docstatus"), 1)

	def test_transfer_to_new_account_adds_budget_line(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})
		rev = s.make_revision(
			self.fy,
			"Transfer",
			[("From", budget, s.ACCT_A, 30000), ("To", budget, s.ACCT_C, 30000)],
		)
		self.assertEqual(rev.lines[1].is_new_account, 1)
		s.approve(rev)
		row = s.budget_row(budget, s.ACCT_C)
		self.assertEqual(row.budget_amount, 30000)
		self.assertEqual(row.custom_original_amount, 0)

	def test_cross_budget_transfer(self):
		b1 = s.make_budget(self.fy, {s.ACCT_A: 100000})
		b2 = s.make_budget(self.fy, {s.ACCT_A: 10000})
		s.approve(
			s.make_revision(self.fy, "Transfer", [("From", b1, s.ACCT_A, 25000), ("To", b2, s.ACCT_A, 25000)])
		)
		self.assertEqual(s.budget_row(b1, s.ACCT_A).budget_amount, 75000)
		self.assertEqual(s.budget_row(b2, s.ACCT_A).budget_amount, 35000)

	def test_reduction_above_available_is_refused(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})
		s.book_expense(budget, s.ACCT_A, 70000)
		with self.assertRaisesRegex(frappe.ValidationError, "available"):
			s.make_revision(self.fy, "Reduce", [("From", budget, s.ACCT_A, 40000)])
		rev = s.approve(s.make_revision(self.fy, "Reduce", [("From", budget, s.ACCT_A, 30000)]))
		self.assertEqual(rev.lines[0].actual_expense, 70000)
		self.assertEqual(s.budget_row(budget, s.ACCT_A).budget_amount, 70000)

	def test_open_purchase_orders_count_as_used(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000}, action="Warn")
		s.make_purchase_order(budget, s.ACCT_A, 60000)
		rev = s.make_revision(self.fy, "Reduce", [("From", budget, s.ACCT_A, 10000)])
		line = rev.lines[0]
		self.assertEqual((line.committed_amount, line.available_amount), (60000, 40000))

		frappe.db.set_single_value("Budget Control Settings", "include_committed", 0)
		rev = s.make_revision(self.fy, "Reduce", [("From", budget, s.ACCT_A, 90000)])
		self.assertEqual(rev.lines[0].available_amount, 100000)

	def test_spend_during_approval_is_checked_again_at_submit(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000}, action="Warn")
		rev = s.make_revision(self.fy, "Reduce", [("From", budget, s.ACCT_A, 50000)])
		rev = s.run_workflow(rev, (s.REQUESTER, "Send for Review"), (s.CONTROLLER, "Verify"))
		s.book_expense(budget, s.ACCT_A, 60000)
		with self.assertRaisesRegex(frappe.ValidationError, "available"):
			s.run_workflow(rev, (s.APPROVER, "Approve"))
		self.assertEqual(s.budget_row(budget, s.ACCT_A).budget_amount, 100000)

	def test_cancel_restores_and_never_goes_below_spend(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})
		rev = s.approve(s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 50000)]))
		s.run_workflow(rev, ("Administrator", "Cancel"))
		row = s.budget_row(budget, s.ACCT_A)
		self.assertEqual((row.budget_amount, row.custom_total_increase), (100000, 0))

		rev = s.approve(s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 50000)]))
		s.book_expense(budget, s.ACCT_A, 130000)
		with self.assertRaisesRegex(frappe.ValidationError, "cannot go down"):
			s.run_workflow(rev, ("Administrator", "Cancel"))

	def test_line_rules(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000, s.ACCT_B: 50000})
		cases = {
			"not balanced": [("From", budget, s.ACCT_A, 20000), ("To", budget, s.ACCT_B, 10000)],
			"already in row": [("From", budget, s.ACCT_A, 100), ("To", budget, s.ACCT_A, 100)],
			"not on Budget": [("From", budget, s.ACCT_C, 100), ("To", budget, s.ACCT_A, 100)],
		}
		for message, lines in cases.items():
			with self.subTest(message), self.assertRaisesRegex(frappe.ValidationError, message):
				s.make_revision(self.fy, "Transfer", lines)
		with self.assertRaisesRegex(frappe.ValidationError, "only have To lines"):
			s.make_revision(self.fy, "Increase", [("From", budget, s.ACCT_A, 100)])

	def test_requester_cannot_approve_own_revision(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})
		rev = s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 1000)], user=s.CFO)
		rev = s.run_workflow(rev, ("Administrator", "Send for Review"), (s.CONTROLLER, "Verify"))
		with self.assertRaises(frappe.ValidationError):
			s.run_workflow(rev, (s.CFO, "Approve"))
		self.assertEqual(s.run_workflow(rev, (s.APPROVER, "Approve")).docstatus, 1)

	def test_amount_based_approval_level(self):
		settings = frappe.get_single("Budget Control Settings")
		settings.append("approval_levels", {"from_amount": 0, "to_amount": 100000, "role": "Budget Approver"})
		settings.append(
			"approval_levels", {"from_amount": 100000.01, "to_amount": 0, "role": "Accounts Manager"}
		)
		settings.save()
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})

		rev = s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 150000)])
		self.assertEqual((rev.approval_level, rev.approver_role), (2, "Accounts Manager"))
		rev = s.run_workflow(rev, (s.REQUESTER, "Send for Review"), (s.CONTROLLER, "Verify"))
		with self.assertRaises(frappe.PermissionError):
			s.run_workflow(rev, (s.APPROVER, "Approve"))
		self.assertEqual(s.run_workflow(rev, (s.CFO, "Approve")).docstatus, 1)

	def test_increase_cap(self):
		frappe.db.set_single_value("Budget Control Settings", "max_increase_percent", 20)
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})
		s.approve(s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 15000)]))
		with self.assertRaisesRegex(frappe.ValidationError, "cap"):
			s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 6000)])

	def test_revised_budget_cannot_be_cancelled(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000})
		s.approve(s.make_revision(self.fy, "Increase", [("To", budget, s.ACCT_A, 1000)]))
		with self.assertRaisesRegex(frappe.ValidationError, "has submitted Budget Revisions"):
			frappe.get_doc("Budget", budget.name).cancel()

	def test_form_helpers(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000, s.ACCT_B: 50000})
		s.book_expense(budget, s.ACCT_A, 25000)
		d = availability.get_line_details(budget.name, s.ACCT_A)
		self.assertEqual(
			(d["budget_amount"], d["actual_expense"], d["available_amount"]), (100000, 25000, 75000)
		)
		self.assertEqual(availability.get_line_details(budget.name)["against_value"], budget.cost_center)
		accounts = availability.get_budget_accounts("Account", "", "name", 0, 20, {"budget": budget.name})
		self.assertEqual(sorted(a[0] for a in accounts), [s.ACCT_A, s.ACCT_B])

	def test_reports(self):
		budget = s.make_budget(self.fy, {s.ACCT_A: 100000, s.ACCT_B: 50000})
		s.book_expense(budget, s.ACCT_A, 10000)
		rev = s.approve(
			s.make_revision(
				self.fy, "Transfer", [("From", budget, s.ACCT_A, 20000), ("To", budget, s.ACCT_B, 20000)]
			)
		)
		filters = {"company": s.COMPANY, "fiscal_year": self.fy, "budget": budget.name}

		_cols, data = revised_budget_vs_actual.execute(filters)
		a = next(r for r in data if r.account == s.ACCT_A)
		self.assertEqual(
			(a.original_amount, a.total_reduction, a.budget_amount, a.actual_expense, a.available_amount),
			(100000, 20000, 80000, 10000, 70000),
		)
		for r in data:
			self.assertEqual(r.original_amount + r.total_increase - r.total_reduction, r.budget_amount)

		_cols, data = budget_revision_register.execute(filters)
		self.assertEqual([(r.revision, r.change) for r in data], [(rev.name, -20000), (rev.name, 20000)])
		self.assertEqual(data[0].status, "Approved")
