"""Notifications for Budget Revision (FR-15).

The next approver is told by the workflow itself ("Send Email Alert" is on in
the Budget Revision Approval workflow). This module tells the requester when
their revision is approved or rejected: a bell notification, plus an email if
the user's notification settings allow it.
"""

import frappe
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification


def notify_requester(doc, subject):
	if not doc.owner or doc.owner == frappe.session.user or doc.owner in ("Administrator", "Guest"):
		return
	enqueue_create_notification(
		doc.owner,
		{
			"type": "Alert",
			"document_type": doc.doctype,
			"document_name": doc.name,
			"subject": subject,
			"from_user": frappe.session.user,
		},
	)
