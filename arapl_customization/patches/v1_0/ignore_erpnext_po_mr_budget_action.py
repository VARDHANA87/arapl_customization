"""Existing Budgets: leave the PO / MR budget stop to ARAPL's own check.

See arapl_customization.budget_control.po_mr_check. Runs only if Accounts Settings >
"Enable PO Budget Validation" is ticked; switching it on later does the same from the
Accounts Settings on_update hook.
"""

from arapl_customization.budget_control.po_mr_check import (
	apply_to_existing_budgets,
	arapl_check_enabled,
)


def execute():
	if arapl_check_enabled():
		apply_to_existing_budgets()
