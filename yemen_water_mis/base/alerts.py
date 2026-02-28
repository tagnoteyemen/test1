
# ============================================================
# Yemen Water MIS - Alert & Notification Engine
# Covers: Alerts, notifications, threshold monitoring,
#         scheduling, event configuration
# ============================================================

import frappe
from frappe import _
from frappe.utils import today, now_datetime, flt


# ----------------------------------------------------------
# ALERT TYPES
# ----------------------------------------------------------
ALERT_TYPES = {
    "OVERDUE_BILL":       {"label": "فاتورة متأخرة",            "severity": "warning"},
    "HIGH_NRW":           {"label": "نسبة مياه غير مدرة مرتفعة","severity": "danger"},
    "LOW_COLLECTION":     {"label": "ضعف التحصيل",              "severity": "warning"},
    "WORKFLOW_PENDING":   {"label": "إجراء معلق في سير العمل",  "severity": "info"},
    "SYSTEM_BACKUP":      {"label": "تذكير نسخ احتياطي",        "severity": "info"},
    "DISCONNECTION_DUE":  {"label": "موعد قطع الخدمة",          "severity": "danger"},
    "USER_INACTIVE":      {"label": "مستخدم غير نشط",           "severity": "info"},
    "BUDGET_EXCEEDED":    {"label": "تجاوز الميزانية",           "severity": "danger"},
}


def on_new_alert(doc, method):
    """Triggered when a new MIS Alert is created. Dispatches immediately."""
    dispatch_alert(doc)


def dispatch_pending_alerts():
    """
    Runs hourly via scheduler.
    Finds all scheduled undelivered alerts and sends them.
    """
    pending = frappe.get_all(
        "MIS Alert",
        filters={"status": "Pending", "scheduled_at": ["<=", now_datetime()]},
        fields=["name"]
    )
    for a in pending:
        alert = frappe.get_doc("MIS Alert", a.name)
        dispatch_alert(alert)


def dispatch_alert(alert_doc):
    """
    Sends an alert via:
    1. Frappe in-app notification
    2. Email (if configured)
    3. System log
    """
    recipients = _get_alert_recipients(alert_doc)

    for user_email in recipients:
        # In-app notification
        frappe.publish_realtime(
            event="mis_alert",
            message={
                "type":     alert_doc.alert_type,
                "title":    ALERT_TYPES.get(alert_doc.alert_type, {}).get("label", alert_doc.alert_type),
                "message":  alert_doc.message,
                "severity": ALERT_TYPES.get(alert_doc.alert_type, {}).get("severity", "info"),
            },
            user=user_email
        )

        # Email notification
        if alert_doc.get("send_email"):
            frappe.sendmail(
                recipients=[user_email],
                subject=f"[Yemen Water MIS] {alert_doc.message}",
                message=f"""
                    <p><strong>نوع التنبيه:</strong> {alert_doc.alert_type}</p>
                    <p><strong>الرسالة:</strong> {alert_doc.message}</p>
                    <p><strong>التاريخ:</strong> {today()}</p>
                    <hr/>
                    <small>Yemen Water MIS | UWSS-PMU Aden</small>
                """
            )

    # Update status
    frappe.db.set_value("MIS Alert", alert_doc.name, "status", "Sent")
    frappe.db.commit()


def check_threshold_alerts():
    """
    Runs hourly. Checks KPI thresholds and creates alerts automatically.
    """
    # Example: flag overdue bills
    overdue_count = frappe.db.count(
        "Water Billing",
        {"status": "Overdue"}
    )
    if overdue_count > 0:
        _create_alert(
            alert_type="OVERDUE_BILL",
            message=f"يوجد {overdue_count} فاتورة متأخرة تحتاج إلى مراجعة",
            send_email=False
        )


def _create_alert(alert_type, message, send_email=False, scheduled_at=None, reference_doctype=None, reference_name=None):
    """Helper: Creates a new MIS Alert record."""
    doc = frappe.get_doc({
        "doctype":            "MIS Alert",
        "alert_type":         alert_type,
        "message":            message,
        "send_email":         send_email,
        "scheduled_at":       scheduled_at or now_datetime(),
        "status":             "Pending",
        "reference_doctype":  reference_doctype,
        "reference_name":     reference_name,
    })
    doc.insert(ignore_permissions=True)
    frappe.db.commit()
    return doc.name


def _get_alert_recipients(alert_doc):
    """Returns list of user emails who should receive this alert."""
    # Super Admins always get alerts
    super_admins = frappe.get_all(
        "Has Role",
        filters={"role": "LWSC Super Admin"},
        fields=["parent"],
        pluck="parent"
    )
    return list(set(super_admins))
