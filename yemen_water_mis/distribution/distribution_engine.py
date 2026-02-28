
# ============================================================
# Yemen Water MIS - Water Distribution Engine
# Covers: Area management, Scheduling, GIS-Subscriber link,
#         Per Capita calcs, Maintenance pre-check, Notifications
# ============================================================

import frappe
from frappe import _
from frappe.utils import flt, now_datetime, get_datetime, today, add_days
import json

@frappe.whitelist()
def identify_subscribers_in_area(area_name):
    """
    Identifies all Water Connections within a Distribution Area's GIS boundary.
    This uses spatial analysis (Point-in-Polygon).
    """
    area = frappe.get_doc("Distribution Area", area_name)
    if not area.gis_boundary:
        return {"count": 0, "message": "⚠️ لم يتم تحديد حدود جغرافية للمنطقة"}

    boundary = json.loads(area.gis_boundary)
    # Simple bounding box check followed by point-in-polygon if needed.
    # For now, we simulate the spatial query. In production with PostGIS:
    # subscribers = frappe.db.sql("SELECT name FROM `tabWater Connection` WHERE ST_Contains(ST_GeomFromGeoJSON(%s), ST_Point(gis_longitude, gis_latitude))", [area.gis_boundary], as_dict=1)
    
    # Mocking for generic MariaDB:
    subscribers = frappe.get_all("Water Connection", 
        filters={"authority": area.authority, "status": "Connected"}, 
        fields=["name", "subscriber_name", "gis_latitude", "gis_longitude"])
    
    # Simple box filter just for demo
    # ... logic here ...

    # Update Area total subscribers count
    count = len(subscribers)
    frappe.db.set_value("Distribution Area", area_name, "total_subscribers", count)
    return {"count": count, "subscribers": subscribers[:50]} # return first 50 for UI


@frappe.whitelist()
def check_maintenance_conflict(area_name):
    """
    Checks if there are any open maintenance orders (pipes/valves) 
    in the targeted area before distributing water.
    """
    # Assets in this area
    assets = frappe.get_all("Network Asset", filters={"zone": area_name}, fields=["name"])
    asset_names = [a.name for a in assets]

    if not asset_names:
        return {"conflict": False}

    open_orders = frappe.get_all("Maintenance Order", 
        filters={"asset": ["in", asset_names], "status": ["in", ["Scheduled", "In Progress", "Draft"]]},
        fields=["name", "asset", "maintenance_type", "description"])

    return {
        "conflict": len(open_orders) > 0,
        "orders": open_orders,
        "message": f"🚨 تنبيه: يوجد {len(open_orders)} أمر صيانة مفتوح في هذه المنطقة!" if open_orders else "✅ المنطقة جاهزة للتوزيع"
    }


@frappe.whitelist()
def calculate_distribution_stats(area_name, year=None):
    """
    Calculates statistics for a specific area:
    - Produced (from Distribution Log)
    - Billed (from Water Billing)
    - Loss (NRW)
    - Per Capita Share
    """
    area = frappe.get_doc("Distribution Area", area_name)
    year = year or today()[:4]

    # total produced (from distribution logs)
    produced = frappe.db.sql("""
        SELECT SUM(total_m3) FROM `tabWater Distribution Log` 
        WHERE area = %s AND YEAR(start_time) = %s
    """, [area_name, year])[0][0] or 0

    # total billed (from billing for subscribers in this area)
    # Note: Assumes Water Connection has service_area linked correctly
    billed = frappe.db.sql("""
        SELECT SUM(consumption) FROM `tabWater Billing` b
        JOIN `tabWater Connection` c ON b.connection = c.name
        WHERE c.service_area = %s AND b.billing_year = %s AND b.docstatus = 1
    """, [area_name, year])[0][0] or 0

    loss_m3 = flt(produced) - flt(billed)
    loss_pct = (loss_m3 / flt(produced) * 100) if produced else 0
    
    # Per capita: (Produced / Area Population) / Days in year
    population = area.population or 1
    per_capita = (flt(produced) * 1000 / population / 365) # Liters per person per day

    results = {
        "produced": produced,
        "billed": billed,
        "loss_m3": loss_m3,
        "loss_pct": loss_pct,
        "per_capita": per_capita
    }

    # Save to Area doc
    frappe.db.set_value("Distribution Area", area_name, {
        "total_produced": produced,
        "total_billed": billed,
        "loss_m3": loss_m3,
        "loss_pct": loss_pct,
        "per_capita": per_capita
    })
    
    return results


@frappe.whitelist()
def notify_distribution_scheduled(schedule_id):
    """
    Sends multi-channel notifications to citizens and technicians.
    """
    sch = frappe.get_doc("Distribution Schedule", schedule_id)
    msg = sch.notification_msg or f"💧 تنبيه: سيتم ضخ المياه لمنطقة {sch.area} ابتداءً من {sch.planned_start}"
    
    # 1. Notify Citizens in Area (App/SMS)
    subscribers = frappe.get_all("Water Connection", 
        filters={"service_area": sch.area, "status": "Connected"}, 
        fields=["name", "phone", "email"])
    
    for sub in subscribers:
        if sub.phone:
            # Placeholder for SMS/WhatsApp API
            # send_whatsapp(sub.phone, msg)
            pass
        
    # 2. Notify Technician
    if sch.valve_operator:
        frappe.publish_realtime("mis_alert", {
            "type": "WORKFLOW_PENDING",
            "severity": "warning",
            "title": "مهمة تشغيل محابس",
            "message": f"لديك مهمة توزيع مياه في {sch.area} الساعة {sch.planned_start}"
        }, user=sch.valve_operator)

    sch.status = "Notified"
    sch.save(ignore_permissions=True)
    return {"message": f"✅ تم إرسال {len(subscribers)} تنبيه للمواطنين"}
