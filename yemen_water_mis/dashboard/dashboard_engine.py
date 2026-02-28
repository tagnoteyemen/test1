
# ============================================================
# Yemen Water MIS - TOMMS Dashboard & KPI Engine
# Aggregates technical, cost, and maintenance indicators
# ============================================================

import frappe
from frappe import _
from frappe.utils import flt, today, now_datetime, get_datetime, add_days
import json

@frappe.whitelist()
def get_technical_dashboard_data(authority=None):
    """
    Core function for the Visual Dashboard.
    Collects: Productivity, Energy, Water Loss, and Maintenance stats.
    """
    filters = {"authority": authority} if authority else {}
    
    # 1. Production vs Loss
    prod_data = frappe.db.sql("""
        SELECT SUM(produced_m3) as total_prod, SUM(billed_m3) as total_billed, SUM(water_loss_m3) as total_loss
        FROM `tabWater Loss Record`
        WHERE authority = %s OR %s IS NULL
    """, [authority, authority], as_dict=1)[0]

    # 2. Energy KPI: Specific Energy (kWh/m3)
    energy_stats = frappe.db.sql("""
        SELECT AVG(electricity_kwh / output_m3) as avg_specific_energy
        FROM `tabEnergy Consumption`
        WHERE (authority = %s OR %s IS NULL) AND output_m3 > 0
    """, [authority, authority], as_dict=1)[0]

    # 3. Maintenance Frequency (Workshop & Field)
    workshop_count = frappe.db.count("Workshop Maintenance Entry", filters)
    field_maint_count = frappe.db.count("Maintenance Order", filters)

    # 4. Expenditure: Sum of maintenance costs + fuel costs
    maint_cost = frappe.db.sql("""
        SELECT SUM(total_cost) FROM `tabMaintenance Order`
        WHERE (authority = %s OR %s IS NULL) AND docstatus = 1
    """, [authority, authority])[0][0] or 0
    
    workshop_cost = frappe.db.sql("""
        SELECT SUM(total_cost) FROM `tabWorkshop Maintenance Entry`
        WHERE authority = %s OR %s IS NULL
    """, [authority, authority])[0][0] or 0

    return {
        "production": {
            "total_m3": flt(prod_data.total_prod),
            "billed_m3": flt(prod_data.total_billed),
            "loss_pct": round((flt(prod_data.total_loss)/flt(prod_data.total_prod)*100), 2) if prod_data.total_prod else 0
        },
        "energy": {
            "specific_energy": round(flt(energy_stats.avg_specific_energy), 3)
        },
        "maintenance": {
            "total_orders": field_maint_count + workshop_count,
            "workshop_entries": workshop_count,
            "total_expenditure": flt(maint_cost) + flt(workshop_cost)
        },
        "realtime_kpi": get_latest_sensor_data(authority)
    }

def get_latest_sensor_data(authority=None):
    """Fetches latest V, A, P, L readings for dashboard gauges."""
    # This would aggregate from 'Technical KPI Log'
    latest = frappe.db.sql("""
        SELECT AVG(voltage) as v, AVG(ampere) as a, AVG(pressure) as p, AVG(water_level) as l
        FROM `tabTechnical KPI Log`
        WHERE timestamp > NOW() - INTERVAL 24 HOUR
    """, as_dict=1)[0]
    return latest

@frappe.whitelist()
def sync_to_mobile_staff(log_name):
    """
    Sends critical technical alerts to staff mobile phones.
    """
    log = frappe.get_doc("Technical KPI Log", log_name)
    if flt(log.voltage) < 180 or flt(log.pressure) > 10:
        msg = f"⚠️ إنذار فني طارئ: {log.asset} | جهد: {log.voltage}V | ضغط: {log.pressure}Bar"
        # Logic to send via WhatsApp/SMS
        frappe.publish_realtime("mis_alert", {
            "type": "TECHNICAL_ALERT",
            "severity": "danger",
            "title": "خطر فني في الموقع",
            "message": msg
        })
    return {"status": "Notified"}
