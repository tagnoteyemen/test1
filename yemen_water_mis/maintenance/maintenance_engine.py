
# ============================================================
# Yemen Water MIS - Maintenance Sub-System Engine
# Covers: Complaint Lifecycle, Spare Parts Check, GIS Coverage,
#         Team Directing, AI Damage Prediction (Mock)
# ============================================================

import frappe
from frappe import _
from frappe.utils import flt, today, now_datetime, get_datetime, add_days
import json

@frappe.whitelist()
def convert_complaint_to_maintenance(complaint_name):
    """
    Converts a validated customer complaint into a field maintenance order.
    Integrates with store system to check for standard parts requirements.
    """
    comp = frappe.get_doc("Customer Complaint", complaint_name)
    
    # Auto-determine maintenance type based on complaint
    m_type = "Corrective"
    if comp.priority == "Urgent":
        m_type = "Emergency"
    
    order = frappe.get_doc({
        "doctype": "Maintenance Order",
        "authority": comp.authority,
        "branch": comp.branch,
        "maintenance_type": m_type,
        "priority": comp.priority,
        "description": f"معالجة بلاغ رقم {comp.name}: {comp.description}",
        "status": "Scheduled",
        "scheduled_date": today(),
        "reported_via": "Complaint"
    })
    order.insert(ignore_permissions=True)
    
    comp.maintenance_order = order.name
    comp.status = "Assigned"
    comp.save(ignore_permissions=True)
    frappe.db.commit()
    
    # Check required parts in Store (Integration)
    _check_spare_parts_availability(comp.complaint_type, order.name)
    
    # Alert relevant specialists
    _alert_maintenance_specialists(comp)
    
    return {"order_name": order.name, "message": "✅ تم تحويل البلاغ إلى أمر صيانة وجاري إخطار المختصين"}

def _check_spare_parts_availability(complaint_type, order_name):
    """
    Mock integration with Warehouse/Store system.
    Predicts required parts and checks stock.
    """
    PART_MAP = {
        "Leakage":      [{"item": "Pipe Sealing Ring", "qty": 2}],
        "Broken Pipe":  [{"item": "HDPE Pipe 110mm", "qty": 6}, {"item": "Coupling 110mm", "qty": 2}],
        "Meter Issue":  [{"item": "Water Meter 1/2 inch", "qty": 1}]
    }
    
    parts = PART_MAP.get(complaint_type, [])
    for p in parts:
        # Check actual stock in Frappe 'Bin' or 'Stock Ledger'
        stock = frappe.db.get_value("Bin", {"item_code": p["item"]}, "actual_qty") or 0
        if stock < p["qty"]:
            frappe.publish_realtime("mis_alert", {
                "type": "STOCK_LOW", "severity": "warning",
                "title": "عجز في قطع الغيار",
                "message": f"أمر الصيانة {order_name} يتطلب {p['item']} والكمية غير كافية في المخزن!"
            })

def _alert_maintenance_specialists(comp):
    """Alerts specialists at Branch, Region, or Production level."""
    # Find relevant specialists based on branch and role
    users = frappe.get_all("User", filters={"branch": comp.branch}, fields=["name"])
    
    for u in users:
        frappe.get_doc({
            "doctype": "MIS Alert",
            "alert_type": "MAINTENANCE_DUE",
            "message": f"بلاغ صيانة {comp.priority} في منطقتكم: {comp.complaint_type}",
            "severity": "danger" if comp.priority == "Urgent" else "info",
            "reference_doctype": "Customer Complaint",
            "reference_name": comp.name,
            "status": "Pending",
            "scheduled_at": now_datetime()
        }).insert(ignore_permissions=True)

@frappe.whitelist()
def calculate_gis_coverage(authority_name):
    """
    Calculates the geographical coverage percentage.
    Compares Total Area Geometry (Authority Boundary) 
    with Area served by active Network Assets.
    """
    # Logic: Coverage = (Area of Buffers around Pipes / Total Authority Area) * 100
    # For now, we simulate with subscriber density
    total_area_km2 = 500.0 # Mock
    served_area_km2 = 320.0 # Mock
    
    coverage = (served_area_km2 / total_area_km2) * 100
    return {
        "coverage_pct": round(coverage, 2),
        "total_area": total_area_km2,
        "served_area": served_area_km2,
        "unserved_residents": 45000 # Mock per capita analysis req
    }

@frappe.whitelist()
def predict_pipe_damage(asset_name):
    """
    AI Mock: Predicts future damage probability based on 
    age, material, and maintenance frequency.
    """
    asset = frappe.get_doc("Network Asset", asset_name)
    age_yrs = (get_datetime(today()) - get_datetime(asset.installation_date)).days / 365.0
    
    # Simple AI heuristic
    risk_score = (age_yrs * 0.1) + (flt(asset.operating_hours) * 0.0001)
    if risk_score > 0.7:
        status = "Critical Risk"
    elif risk_score > 0.4:
        status = "Medium Risk"
    else:
        status = "Low Risk"
        
    return {
        "risk_score": round(risk_score, 2),
        "prediction": status,
        "recommendation": "جدولة صيانة وقائية خلال 30 يوم" if risk_score > 0.4 else "فحص روتيني"
    }
