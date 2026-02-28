
# ============================================================
# Yemen Water MIS - Chat Manager (Python/API side)
# Covers: Storing chat messages with attachments,
#         retrieving conversation history
# ============================================================

import frappe
from frappe import _
from frappe.utils import now_datetime


@frappe.whitelist()
def send_message(reference_doctype, reference_name, message, attachment=""):
    """
    API to send a chat message linked to a document.
    Called from the JS chat dialog.
    """
    if not message and not attachment:
        frappe.throw(_("لا يمكن إرسال رسالة فارغة"))

    frappe.get_doc({
        "doctype":            "MIS Chat Message",
        "reference_doctype":  reference_doctype,
        "reference_name":     reference_name,
        "sender":             frappe.session.user,
        "sender_name":        frappe.db.get_value("User", frappe.session.user, "full_name"),
        "message":            message,
        "attachment":         attachment,
        "sent_at":            now_datetime(),
    }).insert(ignore_permissions=True)

    frappe.db.commit()

    # Notify other users watching this document (real-time)
    frappe.publish_realtime(
        event="mis_chat_message",
        message={
            "reference_doctype": reference_doctype,
            "reference_name":    reference_name,
            "sender":            frappe.session.user,
            "message":           message,
        },
        doctype=reference_doctype,
        docname=reference_name
    )

    return "ok"


@frappe.whitelist()
def get_messages(reference_doctype, reference_name):
    """
    API to retrieve all chat messages for a specific document.
    Returns paginated, ordered by oldest first.
    """
    return frappe.get_all(
        "MIS Chat Message",
        filters={
            "reference_doctype": reference_doctype,
            "reference_name":    reference_name or ["!=", None],
        },
        fields=["sender", "sender_name", "message", "attachment", "sent_at"],
        order_by="sent_at asc",
        limit=100
    )


@frappe.whitelist()
def get_active_users():
    """
    Returns all currently active/online users with their roles.
    Used in 'View Active Users' panel.
    """
    # Frappe stores active sessions in tabSessions
    active_sessions = frappe.db.sql("""
        SELECT DISTINCT s.user, u.full_name, u.user_image,
               GROUP_CONCAT(r.role SEPARATOR ', ') as roles
        FROM `tabSessions` s
        JOIN `tabUser` u ON s.user = u.name
        LEFT JOIN `tabHas Role` r ON r.parent = u.name
        WHERE s.user != 'Guest'
        AND s.lastupdate >= NOW() - INTERVAL 15 MINUTE
        GROUP BY s.user
        ORDER BY u.full_name
    """, as_dict=True)
    return active_sessions
