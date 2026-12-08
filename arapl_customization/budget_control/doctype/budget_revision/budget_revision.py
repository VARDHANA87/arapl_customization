# Copyright (c) 2026, 8848digital and contributors
# For license information, please see license.txt

"""Budget Revision: increase, reduce or transfer a submitted Budget.

Rules (numbers as in the BRD):
 1. Only a submitted Budget can be revised; all lines share the revision's
    company and fiscal year.
 2. available = current budget - used (see budget_control.availability).
 3. A From line can never take more than its available amount.
 4. Transfer: From total = To total. Increase: To lines only. Reduce: From only.
 5. One budget line cannot be both From and To (or appear twice).
 6. The approver cannot be the person who created the revision, and must hold
    the role set for the amount in Budget Control Settings.
 7. Availability is checked again at submit, with the budget rows locked.
 8. Submit writes the change into Budget Account rows (budget_control.apply).
 9. Cancel reverses it, never below what is already used.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from arapl_customization import budget_check
from arapl_customization.budget_control.apply import FROM, TO, TOLERANCE, apply_revision
from arapl_customization.budget_control.availability import get_availability, lock_budget_rows
from arapl_customization.budget_control.notify import notify_requester

DIRECTION_FOR_TYPE = {"Increase": TO, "Reduce": FROM}
DEFAULT_APPROVER_ROLE = "Budget Approver"


class BudgetRevision(Document):
	def validate(self):
		if not self.lines:
			frappe.throw(_("Add at least one line"))
		self.set_line_details()
		self.validate_lines()
		self.set_totals()
		self.set_approval_level()
		self.validate_increase_cap()

	def on_update(self):
		if self.has_value_changed("workflow_state") and self.workflow_state == "Rejected":
			notify_requester(self, _("Budget Revision {0} was rejected").format(self.name))

	def before_submit(self):
		self.validate_approver()
		# Rule 7: spending may have happened while the revision waited for approval
		lock_budget_rows([d.budget for d in self.lines])
		db = budget_check._fresh_db()
		try:
			self.set_line_details(db)
		finally:
			if db is not frappe.db:
				db.close()
		self.validate_available()

	def on_submit(self):
		apply_revision(self)
		notify_requester(self, _("Budget Revision {0} was approved").format(self.name))

	def on_cancel(self):
		apply_revision(self, cancel=True)

	def set_line_details(self, db=None):
		for d in self.lines:
			if not d.direction and self.revision_type in DIRECTION_FOR_TYPE:
				d.direction = DIRECTION_FOR_TYPE[self.revision_type]
			line = get_availability(d.budget, d.account, db)
			d.budget_against = line.budget_against
			d.against_value = line.against_value
			d.current_budget = line.budget_amount
			d.actual_expense = line.actual_expense
			d.committed_amount = line.committed_amount
			d.available_amount = line.available_amount
			d.is_new_account = 0 if line.row_name else 1
			d._budget = line

	def validate_lines(self):
		seen = {}
		for d in self.lines:
			b = d._budget
			if b.docstatus != 1:
				frappe.throw(_("Row {0}: Budget {1} is not submitted").format(d.idx, d.budget))
			if b.company != self.company or b.fiscal_year != self.fiscal_year:
				frappe.throw(
					_("Row {0}: Budget {1} is for {2} / {3}, not {4} / {5}").format(
						d.idx, d.budget, b.company, b.fiscal_year, self.company, self.fiscal_year
					)
				)
			if flt(d.amount) <= 0:
				frappe.throw(_("Row {0}: Amount must be more than zero").format(d.idx))

			expected = DIRECTION_FOR_TYPE.get(self.revision_type)
			if expected and d.direction != expected:
				frappe.throw(
					_("Row {0}: a {1} revision can only have {2} lines").format(
						d.idx, _(self.revision_type), _(expected)
					)
				)
			if d.direction == FROM and d.is_new_account:
				frappe.throw(
					_("Row {0}: account {1} is not on Budget {2}").format(d.idx, d.account, d.budget)
				)
			if d.direction == TO and d.is_new_account:
				self.validate_new_account(d)

			key = (d.budget, d.account)
			if key in seen:
				frappe.throw(
					_("Row {0}: {1} / {2} is already in row {3}").format(
						d.idx, d.budget, d.account, seen[key]
					)
				)
			seen[key] = d.idx

		if self.revision_type == "Transfer":
			directions = {d.direction for d in self.lines}
			if directions != {FROM, TO}:
				frappe.throw(_("A Transfer needs at least one From line and one To line"))
		self.validate_available()

	def validate_new_account(self, d):
		acc = frappe.get_cached_value(
			"Account", d.account, ["company", "is_group", "report_type"], as_dict=True
		)
		if not acc or acc.company != self.company or acc.is_group or acc.report_type != "Profit and Loss":
			frappe.throw(
				_("Row {0}: {1} must be a non-group Profit and Loss account of {2}").format(
					d.idx, d.account, self.company
				)
			)

	def validate_available(self):
		for d in self.lines:
			if d.direction == FROM and flt(d.amount) > flt(d.available_amount) + TOLERANCE:
				frappe.throw(
					_(
						"Row {0}: only {1} of {2} on {3} is available (budget {4}, actual {5}, "
						"committed {6}). It cannot be reduced by {7}."
					).format(
						d.idx,
						self.money(max(flt(d.available_amount), 0)),
						frappe.bold(d.account),
						frappe.bold(d.budget),
						self.money(d.current_budget),
						self.money(d.actual_expense),
						self.money(d.committed_amount),
						self.money(d.amount),
					),
					title=_("Not enough budget available"),
				)

	def set_totals(self):
		self.total_increase = sum(flt(d.amount) for d in self.lines if d.direction == TO)
		self.total_reduction = sum(flt(d.amount) for d in self.lines if d.direction == FROM)
		if self.revision_type == "Transfer" and abs(self.total_increase - self.total_reduction) > TOLERANCE:
			frappe.throw(
				_("Transfer is not balanced: From total {0}, To total {1}").format(
					self.money(self.total_reduction), self.money(self.total_increase)
				)
			)

	def set_approval_level(self):
		amount = max(flt(self.total_increase), flt(self.total_reduction))
		self.approval_level, self.approver_role = 1, DEFAULT_APPROVER_ROLE
		levels = frappe.get_all(
			"Budget Approval Level",
			filters={"parent": "Budget Control Settings", "parenttype": "Budget Control Settings"},
			fields=["from_amount", "to_amount", "role"],
			order_by="from_amount asc",
		)
		for level, row in enumerate(levels, start=1):
			if amount >= flt(row.from_amount) and (not flt(row.to_amount) or amount <= flt(row.to_amount)):
				self.approval_level, self.approver_role = level, row.role
				return

	def validate_increase_cap(self):
		"""FR-19: total increases on a line, this one included, within x% of its original."""
		cap = flt(frappe.db.get_single_value("Budget Control Settings", "max_increase_percent"))
		if not cap or self.revision_type != "Increase":
			return
		for d in self.lines:
			b = d._budget
			allowed = b.original_amount * cap / 100
			if b.total_increase + flt(d.amount) > allowed + TOLERANCE:
				frappe.throw(
					_("Row {0}: increases on {1} would reach {2}, over the {3}% cap ({4})").format(
						d.idx,
						frappe.bold(d.account),
						self.money(b.total_increase + flt(d.amount)),
						cap,
						self.money(allowed),
					)
				)

	def validate_approver(self):
		user = frappe.session.user
		if user == self.owner and user != "Administrator":
			frappe.throw(_("You created this Budget Revision, so someone else must approve it"))
		if self.approver_role and self.approver_role not in frappe.get_roles(user):
			frappe.throw(
				_("Approval level {0} needs the role {1}").format(
					self.approval_level, frappe.bold(self.approver_role)
				),
				frappe.PermissionError,
			)

	def money(self, value):
		currency = frappe.get_cached_value("Company", self.company, "default_currency")
		return frappe.utils.fmt_money(flt(value), currency=currency)
