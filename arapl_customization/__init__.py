__version__ = "0.0.1"


def _patch_erpnext_budget_check():
	# ERPNext's budget check counted Purchase Receipts booked through provisional accounting
	# twice (actual expense + unbilled order); see budget_control/ordered_amount.py.
	from arapl_customization.budget_control.ordered_amount import apply_patch

	try:
		apply_patch()
	except ImportError:
		# erpnext not importable (e.g. while the bench is being set up)
		pass


_patch_erpnext_budget_check()
