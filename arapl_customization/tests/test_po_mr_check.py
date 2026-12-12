"""Tests for arapl_customization.budget_control.po_mr_check.

Run (dev / test site only, every test is rolled back):
    bench --site <site> set-config allow_tests true
    bench --site <site> run-tests --module arapl_customization.tests.test_po_mr_check --skip-before-tests
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from arapl_customization.budget_control import po_mr_check
from arapl_customization.budget_control.po_mr_check import IGNORE, PO_MR_ACTION_FIELDS

COMPANY = "ARAPL RAAS PRIVATE LIMITED"
ACCT = "Purchase Maia V3 - RAAS"
BA = "ZZUT-POMR-1"
BA_2 = "ZZUT-POMR-2"
FY = "26-27"


class TestPoMrCheck(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for name in (BA, BA_2):
			if not frappe.db.exists("Budget Allocation", name):
				ba = frappe.get_doc({"doctype": "Budget Allocation", "month": f"unit test {name}"})
				ba.insert(set_name=name, ignore_permissions=True)
				ba.submit()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.local.message_log = []

	def _set_toggle(self, value):
		frappe.db.set_single_value("Accounts Settings", po_mr_check.TOGGLE_FIELD, value)

	def _make_budget(self, action="Stop", submit=True, ba=BA):
		b = frappe.get_doc(
			{
				"doctype": "Budget",
				"company": COMPANY,
				"fiscal_year": FY,
				"budget_against": "Budget Allocation",
				"budget_allocation": ba,
				"applicable_on_material_request": 1,
				"applicable_on_purchase_order": 1,
				"applicable_on_booking_actual_expenses": 1,
				"action_if_annual_budget_exceeded": "Stop",
				"action_if_accumulated_monthly_budget_exceeded": "Warn",
				"accounts": [{"account": ACCT, "budget_amount": 1000}],
				**{f: action for f in PO_MR_ACTION_FIELDS},
			}
		)
		b.insert(ignore_permissions=True)
		if submit:
			b.submit()
		return b

	def _actions(self, name):
		return frappe.db.get_value("Budget", name, list(PO_MR_ACTION_FIELDS), as_dict=True)

	def test_new_budget_set_to_ignore_when_arapl_check_on(self):
		self._set_toggle(1)
		b = self._make_budget("Stop")
		self.assertEqual(set(self._actions(b.name).values()), {IGNORE})

	def test_actual_expense_actions_untouched(self):
		self._set_toggle(1)
		b = self._make_budget("Stop")
		self.assertEqual(
			frappe.db.get_value(
				"Budget",
				b.name,
				["action_if_annual_budget_exceeded", "action_if_accumulated_monthly_budget_exceeded"],
			),
			("Stop", "Warn"),
		)
		self.assertEqual(frappe.db.get_value("Budget", b.name, "applicable_on_purchase_order"), 1)

	def test_budget_left_alone_when_arapl_check_off(self):
		self._set_toggle(0)
		b = self._make_budget("Stop")
		self.assertEqual(set(self._actions(b.name).values()), {"Stop"})

	def test_submitted_budget_cannot_be_set_back_to_stop(self):
		self._set_toggle(0)
		b = self._make_budget("Stop")
		self._set_toggle(1)
		b.reload()
		b.action_if_annual_budget_exceeded_on_po = "Stop"
		b.save()
		self.assertEqual(set(self._actions(b.name).values()), {IGNORE})

	def test_apply_to_existing_budgets_with_comment(self):
		self._set_toggle(0)
		b = self._make_budget("Stop")
		draft = self._make_budget("Warn", submit=False, ba=BA_2)
		changed = po_mr_check.apply_to_existing_budgets()
		self.assertIn(b.name, changed)
		self.assertIn(draft.name, changed)
		self.assertEqual(set(self._actions(b.name).values()), {IGNORE})
		comment = frappe.db.get_value(
			"Comment",
			{"reference_doctype": "Budget", "reference_name": b.name, "comment_type": "Info"},
			"content",
		)
		self.assertIn("Before: action_if_annual_budget_exceeded_on_po: Stop", comment)
		# second run finds nothing left to change
		self.assertNotIn(b.name, po_mr_check.apply_to_existing_budgets())

	def test_cancelled_budget_not_changed(self):
		self._set_toggle(0)
		b = self._make_budget("Stop")
		b.cancel()
		self.assertNotIn(b.name, po_mr_check.apply_to_existing_budgets())
		self.assertEqual(set(self._actions(b.name).values()), {"Stop"})

	def test_switching_arapl_check_on_updates_budgets(self):
		self._set_toggle(0)
		b = self._make_budget("Stop")
		settings = frappe.get_doc("Accounts Settings")
		settings.set(po_mr_check.TOGGLE_FIELD, 1)
		settings.save()
		self.assertEqual(set(self._actions(b.name).values()), {IGNORE})

	def test_patch_does_nothing_when_arapl_check_off(self):
		from arapl_customization.patches.v1_0 import ignore_erpnext_po_mr_budget_action

		self._set_toggle(0)
		b = self._make_budget("Stop")
		ignore_erpnext_po_mr_budget_action.execute()
		self.assertEqual(set(self._actions(b.name).values()), {"Stop"})
		self._set_toggle(1)
		ignore_erpnext_po_mr_budget_action.execute()
		self.assertEqual(set(self._actions(b.name).values()), {IGNORE})
