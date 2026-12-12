"""Shortcut tiles on the Buying workspace for both PO budget reports.

"PO Budget Balance (Company Currency)" already has a Workspace Shortcut row but no tile
in the page layout (Workspace.content), so it never showed. This adds a shortcut row for
"Purchase Order Budget Report" and a tile for both, after the "Purchase Order Analysis"
tile (or after the last tile of "Your Shortcuts" if that one is missing).

Rows and content are written directly, not by saving the Workspace: Buying is a standard
ERPNext workspace, and saving it in developer mode would export it into erpnext's own
files. Safe to run again.
"""

import json

import frappe

WORKSPACE = "Buying"
AFTER_TILE = "Purchase Order Analysis"
SHORTCUTS = (
	# (report, label)
	("Purchase Order Budget Balance With Company Currency", "PO Budget Balance (Company Currency)"),
	("Purchase Order Budget Report", "Purchase Order Budget Report"),
)


def execute():
	if not frappe.db.exists("Workspace", WORKSPACE):
		return

	labels = []
	for report, label in SHORTCUTS:
		if not frappe.db.exists("Report", report):
			continue
		existing = frappe.db.get_value(
			"Workspace Shortcut", {"parent": WORKSPACE, "type": "Report", "link_to": report}, "label"
		)
		labels.append(existing or _add_shortcut_row(report, label))

	if labels:
		_add_tiles(labels)
		frappe.clear_cache()


def _add_shortcut_row(report, label):
	idx = frappe.db.count("Workspace Shortcut", {"parent": WORKSPACE, "parentfield": "shortcuts"})
	frappe.get_doc(
		{
			"doctype": "Workspace Shortcut",
			"parent": WORKSPACE,
			"parenttype": "Workspace",
			"parentfield": "shortcuts",
			"idx": idx + 1,
			"type": "Report",
			"link_to": report,
			"label": label,
		}
	).db_insert()
	return label


def _add_tiles(labels):
	content = json.loads(frappe.db.get_value("Workspace", WORKSPACE, "content") or "[]")
	shown = {b["data"].get("shortcut_name") for b in content if b.get("type") == "shortcut"}
	missing = [label for label in labels if label not in shown]
	if not missing:
		return

	tile_idx = [i for i, b in enumerate(content) if b.get("type") == "shortcut"]
	after = next(
		(i for i in tile_idx if content[i]["data"].get("shortcut_name") == AFTER_TILE),
		tile_idx[-1] if tile_idx else len(content) - 1,
	)
	tiles = [
		{
			"id": frappe.generate_hash(length=10),
			"type": "shortcut",
			"data": {"shortcut_name": label, "col": 3},
		}
		for label in missing
	]
	content[after + 1 : after + 1] = tiles
	frappe.db.set_value("Workspace", WORKSPACE, "content", json.dumps(content), update_modified=False)
