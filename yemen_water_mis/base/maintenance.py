
# ============================================================
# Yemen Water MIS - Database Maintenance & Scheduled Tasks
# Handles: Backup reminders, overdue billing, monthly closing
# ============================================================

import frappe
from frappe import _
from frappe.utils import today, nowdate, add_months, getdate


def daily_backup_reminder():
    """
    Runs every day. Reminds Super Admins to verify backup status.
    ERPNext auto-backup is enabled, but this also sends a notification.
    """
    super_admins = frappe.get_all(
        "Has Role",
        filters={"role": "LWSC Super Admin"},
        fields=["parent"]
    )
    for admin in super_admins:
        frappe.sendmail(
            recipients=[admin.parent],
            subject="Yemen Water MIS - تذكير النسخ الاحتياطي اليومي",
            message=f"""
                <p>مرحباً،</p>
                <p>هذا تذكير يومي بأن النظام قام بعمل نسخة احتياطية تلقائية اليوم: <strong>{today()}</strong></p>
                <p>يرجى التحقق من صحة النسخة الاحتياطية في لوحة إدارة النظام.</p>
                <br/>
                <p>فريق Yemen Water MIS - UWSS-PMU عدن</p>
            """
        )


def check_overdue_bills():
    """
    Runs daily. Flags overdue Water Billing records.
    """
    overdue = frappe.get_all(
        "Water Billing",
        filters={
            "status": "Unpaid",
            "billing_date": ["<", today()]
        },
        fields=["name", "connection", "total_amount"]
    )
    for bill in overdue:
        frappe.db.set_value("Water Billing", bill.name, "status", "Overdue")

    frappe.db.commit()
    if overdue:
        frappe.log_error(
            title="Overdue Bills Detected",
            message=f"تم الكشف عن {len(overdue)} فاتورة متأخرة بتاريخ {today()}"
        )


def monthly_closing():
    """
    Runs on the 1st of each month.
    Generates a financial closing summary per Authority.
    """
    authorities = frappe.get_all("Water Authority", fields=["name", "hq_city"])
    for auth in authorities:
        total_billed = frappe.db.sql("""
            SELECT SUM(wb.total_amount)
            FROM `tabWater Billing` wb
            JOIN `tabWater Connection` wc ON wb.connection = wc.name
            JOIN `tabWater Branch` branch ON wc.branch = branch.name
            WHERE branch.parent_authority = %s
            AND MONTH(wb.billing_date) = MONTH(NOW() - INTERVAL 1 MONTH)
        """, auth.name)[0][0] or 0

        frappe.log_error(
            title=f"Monthly Closing - {auth.name}",
            message=f"إجمالي الإيرادات لشهر {add_months(nowdate(), -1)}: {total_billed} ريال"
        )


def generate_monthly_report():
    """
    Generates and emails a monthly PDF report to MWE Aden (Super Admins).
    """
    # Placeholder: In final version, generates a Frappe Print Format report
    frappe.logger().info("Monthly MIS Report generated for MWE Aden")


def weekly_database_cleanup():
    """
    Cleans up old error logs and temporary data to keep the database lean.
    """
    frappe.db.sql("""
        DELETE FROM `tabError Log`
        WHERE creation < NOW() - INTERVAL 30 DAY
    """)
    frappe.db.commit()
