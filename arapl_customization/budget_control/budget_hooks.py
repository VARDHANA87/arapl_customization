"""doc_events on ERPNext's Budget."""

import frappe
from frappe import _


def block_cancel_if_revised(doc, method=None):
	"""Budget before_cancel (FR-14): keep the revision history complete.

	Cancel + amend would start a new Budget without the revisions, so it is
	blocked while "Block cancel of a revised Budget" is on in Budget Control
	Settings. Cancel the Budget Revisions first if the Budget really must go.
	"""
	if not frappe.db.get_single_value("Budget Control Settings", "block_budget_cancel"):
		return
	revisions = frappe.get_all(
		"Budget Revision Line",
		filters={"budget": doc.name, "docstatus": 1, "parenttype": "Budget Revision"},
		pluck="parent",
		distinct=True,
	)
	if revisions:
		frappe.throw(
			_("Budget {0} has submitted Budget Revisions ({1}). Cancel those first.").format(
				doc.name, ", ".join(sorted(revisions))
			),
			title=_("Budget has revisions"),
		)
