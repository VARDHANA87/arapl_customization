"""Add "Purchase Order Budget Report" to the Buying workspace, Key Reports card.

Placed right after "Purchase Order Budget Balance With Company Currency" (or at the end
of the card if that link is missing). Rows are written directly, not by saving the
Workspace: Buying is a standard ERPNext workspace, and saving it in developer mode
would export it into erpnext's own files.
"""

import frappe

REPORT = "Purchase Order Budget Report"
LABEL = "Purchase Order Budget Report"
WORKSPACE = "Buying"
CARD = "Key Reports"
AFTER = "Purchase Order Budget Balance With Company Currency"


def execute():
	if not (frappe.db.exists("Report", REPORT) and frappe.db.exists("Workspace", WORKSPACE)):
		return
	if frappe.db.exists("Workspace Link", {"parent": WORKSPACE, "link_to": REPORT}):
		return

	links = frappe.get_all(
		"Workspace Link",
		filters={"parent": WORKSPACE, "parenttype": "Workspace", "parentfield": "links"},
		fields=["name", "idx", "type", "label", "link_to"],
		order_by="idx asc",
	)
	in_card, position = False, None
	for row in links:
		if row.type == "Card Break":
			if in_card:
				break  # end of the Key Reports card
			in_card = row.label == CARD
			continue
		if in_card:
			position = row.idx  # last link of the card so far
			if row.link_to == AFTER:
				break
	if position is None:
		return  # no Key Reports card on this site

	link = frappe.qb.DocType("Workspace Link")
	(
		frappe.qb.update(link)
		.set(link.idx, link.idx + 1)
		.where((link.parent == WORKSPACE) & (link.parentfield == "links") & (link.idx > position))
	).run()

	frappe.get_doc(
		{
			"doctype": "Workspace Link",
			"parent": WORKSPACE,
			"parenttype": "Workspace",
			"parentfield": "links",
			"idx": position + 1,
			"type": "Link",
			"label": LABEL,
			"link_type": "Report",
			"link_to": REPORT,
			"is_query_report": 1,
			"onboard": 0,
			"hidden": 0,
		}
	).db_insert()
	frappe.clear_cache()
