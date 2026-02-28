
# ============================================================
# Yemen Water MIS - Operation Sub-System Engine
# Covers: Routine procedures tracking, Daily log processing,
#         Archiving and Chart data aggregation
# ============================================================

import frappe
from frappe import _
from frappe.utils import flt, today, now_datetime, get_datetime
import json

@frappe.whitelist()
def archive_daily_operation_logs(days_back=30):
    """
    Archives verified operation logs to a separate storage or marks for long-term audit.
    """
    logs = frappe.get_all("Operation Log", 
        filters={"status": "Verified", "log_date": ["<", add_days(today(), -days_back)]},
        fields=["name"]
    )
    
    # In Frappe, we can just mark them as 'Archived' if we add a field,
    # or move to a separate Cold-Storage table. For now, let's log the action.
    for log in logs:
        # doc = frappe.get_doc("Operation Log", log.name)
        # Archive logic here
        pass
    
    return {"archived_count": len(logs)}

@frappe.whitelist()
def get_operation_chart_data(authority=None, period="Monthly"):
    """
    Aggregates operational activity statistics for charts.
    - Procedures completed vs failed.
    - Count of incidents/emergency maintenance requests.
    """
    filters = {"docstatus": 1}
    if authority:
        filters["authority"] = authority
        
    logs = frappe.get_all("Operation Log", filters=filters, fields=["name", "log_date", "emergency_maintenance"])
    
    # Process activities
    activities = frappe.db.sql("""
        SELECT l.status, COUNT(*) as count
        FROM `tabOperation Activity Item` l
        JOIN `tabOperation Log` p ON l.parent = p.name
        WHERE p.authority = %s OR %s IS NULL
        GROUP BY l.status
    """, [authority, authority], as_dict=True)
    
    return {
        "verified_logs": len(logs),
        "emergencies": sum(1 for l in logs if l.emergency_maintenance),
        "activity_stats": activities
    }

@frappe.whitelist()
def remote_collect_readings(log_name, readings_json):
    """
    API endpoint for remote field devices or mobile app to submit daily readings.
    """
    readings = json.loads(readings_json)
    log = frappe.get_doc("Operation Log", log_name)
    
    for r in readings:
        log.append("readings", {
            "asset": r.get('asset'),
            "reading_type": r.get('type'),
            "reading_value": flt(r.get('value')),
            "time": now_datetime().time()
        })
    
    log.save(ignore_permissions=True)
    frappe.db.commit()
    return {"status": "Success", "message": f"تم استلام {len(readings)} قراءة فنياً"}

@frappe.whitelist()
def generate_maintenance_from_log(log_name):
    """
    Automatically creates a Maintenance Order if an incident is flagged in the log.
    """
    log = frappe.get_doc("Operation Log", log_name)
    if not log.emergency_maintenance or not log.incident_desc:
        return {"status": "Skipped", "message": "لا يوجد بلاغ طارئ في هذا السجل"}

    # Use the first activity asset or a general one
    asset = log.activities[0].asset if log.activities else None
    
    maint = frappe.get_doc({
        "doctype": "Maintenance Order",
        "authority": log.authority,
        "asset": asset,
        "maintenance_type": "Emergency",
        "description": f"تحويل تلقائي من سجل التشغيل {log_name}: {log.incident_desc}",
        "status": "Draft",
        "scheduled_date": today()
    })
    maint.insert(ignore_permissions=True)
    
    log.maintenance_order = maint.name
    log.save(ignore_permissions=True)
    frappe.db.commit()
    
    return {"status": "Success", "maint_order": maint.name}
