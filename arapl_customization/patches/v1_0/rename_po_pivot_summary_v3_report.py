"""Rename the "Purchase Order Pivot Summary v3" report to
"Purchase Order Budget Balance With Company Currency".

Runs before model sync, so the existing Report record (and its roles, workspace
links and shortcuts) is renamed in place instead of a second report being created
from the new JSON.
"""

import frappe

OLD = "Purchase Order Pivot Summary v3"
NEW = "Purchase Order Budget Balance With Company Currency"
OLD_LABEL = "PO Pivot Summary v3"
NEW_LABEL = "PO Budget Balance (Company Currency)"


def execute():
	if not frappe.db.exists("Report", OLD) or frappe.db.exists("Report", NEW):
		return

	frappe.rename_doc("Report", OLD, NEW, force=True)
	frappe.db.set_value("Report", NEW, "report_name", NEW, update_modified=False)

	# Workspace links / shortcuts that still carry the old short label
	for dt in ("Workspace Link", "Workspace Shortcut"):
		frappe.db.set_value(dt, {"link_to": OLD}, "link_to", NEW, update_modified=False)
		frappe.db.set_value(
			dt, {"link_to": NEW, "label": OLD_LABEL}, "label", NEW_LABEL, update_modified=False
		)

	# Workspace page layout refers to shortcuts by label
	for name, content in frappe.get_all(
		"Workspace", filters={"content": ["like", f"%{OLD_LABEL}%"]}, fields=["name", "content"], as_list=True
	):
		frappe.db.set_value(
			"Workspace", name, "content", content.replace(OLD_LABEL, NEW_LABEL), update_modified=False
		)
