"""Roles and the approval workflow for Budget Revision.

Runs after install and after every migrate. It only creates what is missing, so
changes made to the roles or the workflow in Desk are never overwritten.
"""

import frappe

ROLES = ("Budget Requester", "Budget Controller", "Budget Approver", "Auditor")
WORKFLOW = "Budget Revision Approval"

# state, docstatus, role that may edit in that state
STATES = (
	("Draft", 0, "Budget Requester"),
	("Pending Review", 0, "Budget Controller"),
	("Pending Approval", 0, "Budget Approver"),
	("Approved", 1, "Budget Approver"),
	("Rejected", 0, "Budget Requester"),
	("Cancelled", 2, "Accounts Manager"),
)

# from state, action, to state, role allowed
TRANSITIONS = (
	("Draft", "Send for Review", "Pending Review", "Budget Requester"),
	("Rejected", "Send for Review", "Pending Review", "Budget Requester"),
	("Pending Review", "Verify", "Pending Approval", "Budget Controller"),
	("Pending Review", "Reject", "Rejected", "Budget Controller"),
	("Pending Approval", "Approve", "Approved", "Budget Approver"),
	("Pending Approval", "Reject", "Rejected", "Budget Approver"),
	("Approved", "Cancel", "Cancelled", "Accounts Manager"),
)

STATE_STYLE = {
	"Pending Review": "Warning",
	"Pending Approval": "Warning",
	"Approved": "Success",
	"Rejected": "Danger",
	"Cancelled": "Danger",
}


def after_migrate():
	make_roles()
	make_settings()
	make_workflow()


def make_settings():
	"""Save Budget Control Settings once so its defaults (both checks on) are stored."""
	if not frappe.db.exists("Singles", {"doctype": "Budget Control Settings"}):
		frappe.get_single("Budget Control Settings").save(ignore_permissions=True)


def make_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def make_workflow():
	if frappe.db.exists("Workflow", WORKFLOW):
		return
	for state, _docstatus, _role in STATES:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc(
				{"doctype": "Workflow State", "workflow_state_name": state, "style": STATE_STYLE.get(state)}
			).insert(ignore_permissions=True)
	for action in dict.fromkeys(t[1] for t in TRANSITIONS):
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True
			)

	frappe.get_doc(
		{
			"doctype": "Workflow",
			"workflow_name": WORKFLOW,
			"document_type": "Budget Revision",
			"workflow_state_field": "workflow_state",
			"is_active": 1,
			"send_email_alert": 1,
			"states": [
				{"state": state, "doc_status": str(docstatus), "allow_edit": role}
				for state, docstatus, role in STATES
			],
			"transitions": [
				{
					"state": src,
					"action": action,
					"next_state": dest,
					"allowed": role,
					# Rule 6: whoever raised the revision cannot approve it
					"allow_self_approval": 0 if action == "Approve" else 1,
				}
				for src, action, dest, role in TRANSITIONS
			],
		}
	).insert(ignore_permissions=True)
