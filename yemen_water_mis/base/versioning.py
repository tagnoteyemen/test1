
# ============================================================
# Yemen Water MIS - Process Versioning
# Covers: Create new versions, maintain old versions,
#         independent use of new version
# ============================================================

import frappe
from frappe import _
from frappe.utils import now_datetime
import json


def before_new_version(doc, method):
    """
    Triggered before a new MIS Process Version is created.
    Ensures the previous version is properly archived.
    """
    # Find and archive the currently active version
    active = frappe.get_all(
        "MIS Process Version",
        filters={
            "process_name": doc.process_name,
            "is_active": 1
        },
        fields=["name", "version_number"]
    )
    for old in active:
        frappe.db.set_value("MIS Process Version", old.name, {
            "is_active":   0,
            "archived_at": now_datetime()
        })

    # Auto-set version number
    last_version = frappe.db.get_value(
        "MIS Process Version",
        {"process_name": doc.process_name},
        "MAX(version_number)"
    )
    doc.version_number = (last_version or 0) + 1
    doc.is_active       = 1
    doc.created_at      = now_datetime()


def archive_old_versions():
    """
    Runs monthly. Compresses versions older than 12 months.
    Keeps them accessible but marks as 'Archived'.
    """
    old_versions = frappe.get_all(
        "MIS Process Version",
        filters={
            "is_active":   0,
            "status":      "Inactive",
            "archived_at": ["<", frappe.utils.add_months(frappe.utils.today(), -12)]
        },
        fields=["name"]
    )
    for v in old_versions:
        frappe.db.set_value("MIS Process Version", v.name, "status", "Archived")

    frappe.db.commit()
    frappe.logger().info(f"Archived {len(old_versions)} old process versions")


@frappe.whitelist()
def rollback_to_version(process_name, version_number):
    """
    API: Rollback a process to a specific previous version.
    Accessible from UI buttons.
    """
    version = frappe.db.get_value(
        "MIS Process Version",
        {"process_name": process_name, "version_number": int(version_number)},
        ["name", "process_data"],
        as_dict=True
    )
    if not version:
        frappe.throw(_("الإصدار المطلوب غير موجود"))

    # Deactivate current active version
    frappe.db.sql("""
        UPDATE `tabMIS Process Version`
        SET is_active = 0
        WHERE process_name = %s AND is_active = 1
    """, process_name)

    # Activate target version
    frappe.db.set_value("MIS Process Version", version.name, "is_active", 1)
    frappe.db.commit()

    return {"message": f"تم الرجوع للإصدار {version_number} بنجاح"}


@frappe.whitelist()
def get_version_history(process_name):
    """API: Returns all versions of a process for the Version Manager UI."""
    return frappe.get_all(
        "MIS Process Version",
        filters={"process_name": process_name},
        fields=["name", "version_number", "is_active", "status", "created_at", "created_by"],
        order_by="version_number desc"
    )
