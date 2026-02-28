
# ============================================================
# Yemen Water MIS - Laboratory Management Engine
# Covers: Sample registration, Automated result evaluation,
#         GIS mapping, Sampling reminders, and Scheduling.
# ============================================================

import frappe
from frappe import _
from frappe.utils import flt, today, now_datetime, get_datetime, add_days
import json

@frappe.whitelist()
def evaluate_lab_results(sample_name):
    """
    Analyzes all test elements in a sample and flags violations.
    Sets the overall verdict and alerts authorities if critical.
    """
    sample = frappe.get_doc("Lab Sample", sample_name)
    violations = []
    
    for element in sample.test_elements:
        val = flt(element.result_value)
        # Check low limit
        if element.ref_low and val < flt(element.ref_low):
            element.status = "Critical"
            violations.append(f"{element.element_name}: {val} < {element.ref_low}")
        # Check high limit
        elif element.ref_high and val > flt(element.ref_high):
            element.status = "Critical"
            violations.append(f"{element.element_name}: {val} > {element.ref_high}")
        else:
            element.status = "Normal"

    if violations:
        sample.status = "Violated"
        sample.overall_verdict = "Fail"
        sample.recommendations = "⚠️ انتهاكات معايير الجودة:\n" + "\n".join(violations)
        
        # Auto-create Emergency Maintenance/Alert if serious
        _trigger_quality_alert(sample, violations)
    else:
        sample.status = "Completed"
        sample.overall_verdict = "Pass"
    
    sample.save(ignore_permissions=True)
    frappe.db.commit()
    
    # Update GIS Point
    _sync_sample_to_gis(sample)
    
    return {"status": sample.status, "violations": len(violations)}

def _trigger_quality_alert(sample, violations):
    """Sends immediate alerts to specialists based on violations."""
    msg = f"🚨 تلوث أو تدهور جودة مياه في {sample.sample_source}: {sample.reference_doc or ''}\nالموقع: {sample.location_description or ''}\nأبرز المشاكل: {', '.join(violations[:2])}"
    
    frappe.get_doc({
        "doctype": "MIS Alert",
        "alert_type": "HIGH_NRW", # Reusing water risk alert type
        "message": msg,
        "severity": "danger",
        "status": "Pending",
        "reference_doctype": "Lab Sample",
        "reference_name": sample.name,
        "scheduled_at": now_datetime()
    }).insert(ignore_permissions=True)

def _sync_sample_to_gis(sample):
    """Marks the sample on the GIS map."""
    if not sample.gis_latitude or not sample.gis_longitude:
        return

    properties = {
        "status": sample.status,
        "source": sample.sample_source,
        "verdict": sample.overall_verdict,
        "date": str(sample.sample_date)
    }
    
    # Create GIS Feature
    feature_name = f"LAB-{sample.name}"
    exists = frappe.db.exists("GIS Feature", {"feature_name": feature_name})
    
    geometry = {
        "type": "Point",
        "coordinates": [flt(sample.gis_longitude), flt(sample.gis_latitude)]
    }

    if exists:
        feat = frappe.get_doc("GIS Feature", {"feature_name": feature_name})
        feat.geometry_data = geometry
        feat.properties = properties
        feat.save(ignore_permissions=True)
    else:
        frappe.get_doc({
            "doctype": "GIS Feature",
            "feature_name": feature_name,
            "feature_type": "WATER_QUALITY",
            "authority": sample.customer_authority,
            "geometry_type": "Point",
            "geometry_data": geometry,
            "properties": properties,
            "reference_doctype": "Lab Sample",
            "reference_name": sample.name
        }).insert(ignore_permissions=True)

@frappe.whitelist()
def generate_samples_from_schedule(schedule_id):
    """
    Auto-creates Lab Sample documents from a schedule.
    """
    sch = frappe.get_doc("Lab Sampling Schedule", schedule_id)
    created_count = 0
    
    for target in sch.targets:
        if target.is_collected and not target.sample_reference:
            # Fetch asset info for better data
            asset = frappe.get_doc("Network Asset", target.asset)
            
            new_sample = frappe.get_doc({
                "doctype": "Lab Sample",
                "customer_authority": sch.authority,
                "sample_source": target.source_type,
                "reference_doc": target.asset,
                "sample_date": sch.schedule_date,
                "sampled_by": sch.assigned_to,
                "gis_latitude": asset.gis_latitude,
                "gis_longitude": asset.gis_longitude,
                "location_description": f"سحب آلي من جدولة رقم {sch.name}"
            })
            new_sample.insert(ignore_permissions=True)
            target.sample_reference = new_sample.name
            created_count += 1
            
    sch.status = "Completed" if sch.status != "Missed" else "Missed"
    sch.save(ignore_permissions=True)
    frappe.db.commit()
    
    return {"message": f"✅ تم إنشاء {created_count} عينة مياه بنجاح"}

@frappe.whitelist()
def get_periodic_reminders():
    """
    Checks for upcoming sampling dates and sends alerts.
    """
    upcoming = frappe.get_all("Lab Sampling Schedule", 
        filters={"schedule_date": ["between", [today(), add_days(today(), 2)]], "status": "Pending"},
        fields=["name", "schedule_date", "assigned_to", "sampling_type"]
    )
    
    for sch in upcoming:
        frappe.publish_realtime("mis_alert", {
            "type": "WORKFLOW_PENDING",
            "severity": "info",
            "title": "موعد سحب عينات مياه",
            "message": f"تنبيه: موعد سحب عينات {sch.sampling_type} غداً بتاريخ {sch.schedule_date}"
        }, user=sch.assigned_to)
    
    return len(upcoming)
