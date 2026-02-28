
# ============================================================
# Yemen Water MIS - TOMMS Backend Engine
# Technical Operation & Maintenance Management System
# Covers: Wells, Network Assets, Maintenance, Lab, Distribution,
#         Remote Control, Energy, Water Loss Monitoring
# ============================================================

import frappe
from frappe import _
from frappe.utils import today, now_datetime, flt, cint, add_days
import json


# ----------------------------------------------------------
# WELLS MANAGEMENT
# ----------------------------------------------------------
@frappe.whitelist()
def get_well_performance_summary(authority_name=None):
    """
    Returns production efficiency KPIs for all wells.
    Includes: daily output, energy consumption, pump status.
    """
    filters = {}
    if authority_name:
        filters["authority"] = authority_name

    wells = frappe.get_all("Water Well",
        filters=filters,
        fields=["name","well_name","authority","branch","status",
                "design_capacity_m3_day","current_output_m3_day",
                "well_number", "energy_source"]
    )

    for well in wells:
        design   = flt(well.design_capacity_m3_day)
        current  = flt(well.current_output_m3_day)
        well["efficiency_pct"] = round((current/design*100), 1) if design else 0
        well["performance_status"] = (
            "Excellent" if well["efficiency_pct"] >= 90 else
            "Good"      if well["efficiency_pct"] >= 70 else
            "Fair"      if well["efficiency_pct"] >= 50 else "Poor"
        )

    total_design  = sum(flt(w.design_capacity_m3_day) for w in wells)
    total_current = sum(flt(w.current_output_m3_day)  for w in wells)

    return {
        "wells": wells,
        "summary": {
            "total_wells":        len(wells),
            "active_wells":       sum(1 for w in wells if w.status == "Active"),
            "total_design_m3":    total_design,
            "total_current_m3":   total_current,
            "overall_efficiency": round((total_current/total_design*100),1) if total_design else 0,
        }
    }


@frappe.whitelist()
def log_well_reading(well_name, output_m3, fuel_liters=0, electricity_kwh=0, notes=""):
    """Logs daily well production reading."""
    frappe.get_doc({
        "doctype":           "Energy Consumption",
        "reference_type":   "Water Well",
        "reference_name":    well_name,
        "reading_date":      today(),
        "output_m3":         flt(output_m3),
        "fuel_liters":       flt(fuel_liters),
        "electricity_kwh":   flt(electricity_kwh),
        "specific_energy":   round(flt(electricity_kwh)/flt(output_m3), 4) if flt(output_m3) else 0,
        "notes":             notes,
        "logged_by":         frappe.session.user,
    }).insert(ignore_permissions=True)

    # Update well's current output
    frappe.db.set_value("Water Well", well_name, "current_output_m3_day", output_m3)
    frappe.db.commit()
    return {"message": f"تم تسجيل إنتاج {output_m3} م³ للبئر {well_name}"}


# ----------------------------------------------------------
# NETWORK ASSET MANAGEMENT
# ----------------------------------------------------------
@frappe.whitelist()
def get_network_inventory(authority_name=None, asset_type=None):
    """Returns full inventory of network components."""
    filters = {}
    if authority_name: filters["authority"] = authority_name
    if asset_type:     filters["asset_type"] = asset_type

    assets = frappe.get_all("Network Asset",
        filters=filters,
        fields=["name","asset_name","asset_type","authority","branch",
                "status","installation_date","last_maintenance_date",
                "gis_latitude","gis_longitude","condition_rating"]
    )
    return {
        "assets": assets,
        "count_by_type": frappe.db.sql("""
            SELECT asset_type, COUNT(*) as count, status
            FROM `tabNetwork Asset`
            WHERE authority = %s OR %s IS NULL
            GROUP BY asset_type, status
        """, [authority_name, authority_name], as_dict=True)
    }


@frappe.whitelist()
def schedule_maintenance(asset_name, maintenance_type, scheduled_date, assigned_to, description=""):
    """Creates a new maintenance order for a network asset."""
    asset = frappe.get_doc("Network Asset", asset_name)
    order = frappe.get_doc({
        "doctype":          "Maintenance Order",
        "asset":            asset_name,
        "authority":        asset.authority,
        "branch":           asset.branch,
        "maintenance_type": maintenance_type,
        "priority":         "High" if asset.condition_rating in ["Poor","Critical"] else "Medium",
        "scheduled_date":   scheduled_date,
        "assigned_to":      assigned_to,
        "description":      description,
        "status":           "Scheduled",
    })
    order.insert(ignore_permissions=True)
    frappe.db.commit()

    # Notify assigned technician
    frappe.publish_realtime("mis_alert", {
        "type": "WORKFLOW_PENDING", "severity": "info",
        "title": "أمر صيانة جديد",
        "message": f"تم تعيينك لصيانة {asset_name} بتاريخ {scheduled_date}"
    }, user=assigned_to)

    return {"order_name": order.name}


@frappe.whitelist()
def complete_maintenance(order_name, work_done, parts_used="", next_maintenance_date=None):
    """Marks maintenance as complete and updates asset records."""
    order = frappe.get_doc("Maintenance Order", order_name)
    order.status           = "Completed"
    order.completion_date  = today()
    order.work_performed   = work_done
    order.parts_used       = parts_used
    order.save(ignore_permissions=True)

    # Update the asset's last maintenance date and condition
    frappe.db.set_value("Network Asset", order.asset, {
        "last_maintenance_date": today(),
        "next_maintenance_date": next_maintenance_date or add_days(today(), 90),
        "condition_rating":      "Good",
    })
    frappe.db.commit()
    return {"message": "تم إغلاق أمر الصيانة بنجاح ✅"}


# ----------------------------------------------------------
# WATER QUALITY LABORATORY
# ----------------------------------------------------------
@frappe.whitelist()
def submit_lab_results(sample_name, results_json):
    """
    Processes lab test results.
    Compares to WHO/Yemen standards and flags violations.
    """
    WHO_STANDARDS = {
        "turbidity_ntu":    {"max": 1.0,  "label": "العكارة"},
        "ph":               {"min": 6.5, "max": 8.5, "label": "الرقم الهيدروجيني"},
        "tds_mg_l":         {"max": 500, "label": "المواد الذائبة"},
        "nitrate_mg_l":     {"max": 50,  "label": "النترات"},
        "coliform_per100ml":{"max": 0,   "label": "البكتيريا القولونية"},
        "chlorine_mg_l":    {"min": 0.2, "max": 0.5, "label": "الكلور الحر"},
    }

    results  = json.loads(results_json)
    sample   = frappe.get_doc("Lab Sample", sample_name)
    violations = []

    for param, value in results.items():
        std = WHO_STANDARDS.get(param, {})
        val = flt(value)

        if "max" in std and val > std["max"]:
            violations.append(f"{std.get('label', param)}: {val} (الحد: {std['max']})")
        if "min" in std and val < std["min"]:
            violations.append(f"{std.get('label', param)}: {val} (أدنى: {std['min']})")

    sample.results_data  = results_json
    sample.status        = "Violated" if violations else "Passed"
    sample.violations    = "\n".join(violations)
    sample.tested_date   = today()
    sample.save(ignore_permissions=True)
    frappe.db.commit()

    if violations:
        # Create Critical Alert
        frappe.get_doc({
            "doctype":           "MIS Alert",
            "alert_type":        "HIGH_NRW",
            "message":           f"تحذير جودة مياه: {sample.source_name} - {', '.join(violations[:2])}",
            "severity":          "danger",
            "send_email":        1,
            "scheduled_at":      now_datetime(),
            "status":            "Pending",
            "reference_doctype": "Lab Sample",
            "reference_name":    sample_name,
        }).insert(ignore_permissions=True)
        frappe.db.commit()

    return {
        "status":     sample.status,
        "violations": violations,
        "message":    "عينة مياه مقبولة ✅" if not violations else f"⚠️ {len(violations)} انتهاك(ات) جودة!"
    }


# ----------------------------------------------------------
# WATER LOSS MONITORING (NRW)
# ----------------------------------------------------------
@frappe.whitelist()
def record_water_loss(authority_name, zone_name, produced_m3, billed_m3, period):
    """Records water loss (NRW) data for a distribution zone."""
    nrw_m3  = flt(produced_m3) - flt(billed_m3)
    nrw_pct = round((nrw_m3 / flt(produced_m3) * 100), 2) if flt(produced_m3) else 0

    record = frappe.get_doc({
        "doctype":             "Water Loss Record",
        "authority":            authority_name,
        "zone_name":            zone_name,
        "period":               period,
        "produced_m3":          produced_m3,
        "billed_m3":            billed_m3,
        "water_loss_m3":        nrw_m3,
        "nrw_percentage":       nrw_pct,
        "recorded_date":        today(),
        "status":               "Critical" if nrw_pct > 40 else "Warning" if nrw_pct > 25 else "Normal",
    })
    record.insert(ignore_permissions=True)
    frappe.db.commit()

    if nrw_pct > 25:
        frappe.get_doc({
            "doctype":   "MIS Alert",
            "alert_type":"HIGH_NRW",
            "message":   f"نسبة الفاقد في {zone_name}: {nrw_pct}% - يتجاوز الحد المسموح (25%)",
            "severity":  "danger" if nrw_pct > 40 else "warning",
            "status":    "Pending",
            "scheduled_at": now_datetime(),
        }).insert(ignore_permissions=True)
        frappe.db.commit()

    return {"nrw_m3": nrw_m3, "nrw_pct": nrw_pct, "status": record.status}


# ----------------------------------------------------------
# REMOTE CONTROL
# ----------------------------------------------------------
@frappe.whitelist()
def send_remote_command(asset_name, command, parameters="{}"):
    """
    Sends a remote control command to a network asset (pump/valve/generator).
    Logs the command for audit trail.
    """
    VALID_COMMANDS = {
        "START_PUMP":     "تشغيل المضخة",
        "STOP_PUMP":      "إيقاف المضخة",
        "OPEN_VALVE":     "فتح الصمام",
        "CLOSE_VALVE":    "إغلاق الصمام",
        "START_GENERATOR":"تشغيل المولد",
        "STOP_GENERATOR": "إيقاف المولد",
        "SET_FLOW_RATE":  "ضبط معدل التدفق",
    }

    if command not in VALID_COMMANDS:
        frappe.throw(f"الأمر '{command}' غير معروف")

    # Log the command
    log = frappe.get_doc({
        "doctype":        "Remote Control Log",
        "asset":          asset_name,
        "command":        command,
        "command_label":  VALID_COMMANDS[command],
        "parameters":     parameters,
        "sent_by":        frappe.session.user,
        "sent_at":        now_datetime(),
        "status":         "Sent",
    })
    log.insert(ignore_permissions=True)

    # TODO: In production, integration with SCADA/IoT
    log.status   = "Acknowledged"
    log.response = f"تم إرسال الأمر: {VALID_COMMANDS[command]} للأصل {asset_name}"
    log.save(ignore_permissions=True)
    frappe.db.commit()

    frappe.publish_realtime("tomms_remote_command", {
        "asset":   asset_name,
        "command": command,
        "label":   VALID_COMMANDS[command],
        "by":      frappe.session.user,
        "status":  "Acknowledged"
    })

    return {"log_name": log.name, "message": log.response}


# ----------------------------------------------------------
# WELL SUB-SYSTEM ANALYTICS
# ----------------------------------------------------------
@frappe.whitelist()
def get_well_subsystem_report(well_name=None):
    """
    Detailed analytical report for the Well Sub-System.
    Covers: Production cost per m3, fuel efficiency, maintenance history.
    """
    wells_filter = {"status": ("!=", "Abandoned")}
    if well_name:
        wells_filter["name"] = well_name

    wells = frappe.get_all("Water Well",
        filters=wells_filter,
        fields=["name", "well_name", "well_number", "design_capacity_m3_day", 
                "m3_cost", "avg_production", "energy_source"]
    )

    results = []
    for w in wells:
        # Get latest production readings
        readings = frappe.get_all("Energy Consumption",
            filters={"reference_type": "Water Well", "reference_name": w.name},
            fields=["reading_date", "output_m3", "fuel_liters", "electricity_kwh"],
            order_by="reading_date desc", limit=12
        )

        # Get maintenance history
        maint_orders = frappe.get_all("Well Work Order",
            filters={"well": w.name, "status": "Completed"},
            fields=["work_type", "completion_date", "actual_cost"]
        )

        total_maint_cost = sum(flt(o.actual_cost) for o in maint_orders)
        
        results.append({
            "well": w.well_name,
            "number": w.well_number,
            "m3_cost": w.m3_cost,
            "total_maint_cost": total_maint_cost,
            "efficiency": round((flt(w.avg_production)/flt(w.design_capacity_m3_day)*100), 1) if w.design_capacity_m3_day else 0,
            "readings": readings,
            "maintenance_count": len(maint_orders)
        })

    return results

@frappe.whitelist()
def sync_wells_to_gis():
    """Manual trigger to sync all wells to GIS system."""
    wells = frappe.get_all("Water Well", fields=["name"])
    for w in wells:
        doc = frappe.get_doc("Water Well", w.name)
        doc._sync_gis_feature()
    return {"message": "✅ تم مزامنة بيانات الآبار مع الخريطة بنجاح"}
