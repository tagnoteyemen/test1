
# ============================================================
# Yemen Water MIS - Monitoring Engine
# Covers: Data input monitoring, process status,
#         KPI comparison, event recording
# ============================================================

import frappe
from frappe.utils import today, now_datetime, flt


# KEY PERFORMANCE INDICATORS (KPIs) CONFIG
KPI_CONFIG = {
    "collection_rate_min":   80.0,   # Minimum 80% bill collection rate
    "nrw_max":               25.0,   # Max 25% Non-Revenue Water
    "response_time_max_hrs": 48,     # Max 48 hrs to resolve complaints
    "billing_accuracy_min":  98.0,   # Min 98% billing accuracy
}


def run_daily_kpi_check():
    """Runs daily. Checks all authority KPIs and logs events."""
    authorities = frappe.get_all("Water Authority", fields=["name", "hq_city"])

    for auth in authorities:
        kpis = _calculate_authority_kpis(auth.name)
        _record_kpi_snapshot(auth.name, kpis)

        # Check thresholds and raise alerts
        if kpis.get("collection_rate", 100) < KPI_CONFIG["collection_rate_min"]:
            _create_monitoring_event(
                authority=auth.name,
                event="LOW_COLLECTION",
                value=kpis["collection_rate"],
                threshold=KPI_CONFIG["collection_rate_min"],
                severity="warning"
            )

        if kpis.get("nrw_percent", 0) > KPI_CONFIG["nrw_max"]:
            _create_monitoring_event(
                authority=auth.name,
                event="HIGH_NRW",
                value=kpis["nrw_percent"],
                threshold=KPI_CONFIG["nrw_max"],
                severity="danger"
            )


def weekly_summary_report():
    """Generates weekly KPI summary email for Super Admins."""
    authorities = frappe.get_all("Water Authority", fields=["name", "hq_city"])
    report_lines = []

    for auth in authorities:
        kpis = _calculate_authority_kpis(auth.name)
        report_lines.append(
            f"<tr>"
            f"<td>{auth.name}</td>"
            f"<td>{kpis.get('total_billed', 0):,.0f} YER</td>"
            f"<td>{kpis.get('collection_rate', 0):.1f}%</td>"
            f"<td>{kpis.get('nrw_percent', 0):.1f}%</td>"
            f"</tr>"
        )

    html = f"""
    <h2>Yemen Water MIS - Weekly KPI Report</h2>
    <p>التاريخ: {today()}</p>
    <table border="1" cellpadding="6" style="border-collapse:collapse;width:100%">
      <thead>
        <tr style="background:#2E86AB;color:#fff">
          <th>المؤسسة</th>
          <th>إجمالي الفواتير</th>
          <th>نسبة التحصيل</th>
          <th>نسبة المياه غير المدرة</th>
        </tr>
      </thead>
      <tbody>{"".join(report_lines)}</tbody>
    </table>
    <hr/><small>UWSS-PMU Aden | World Bank | UNOPS</small>
    """

    super_admins = frappe.get_all(
        "Has Role",
        filters={"role": "LWSC Super Admin"},
        pluck="parent"
    )
    frappe.sendmail(
        recipients=super_admins,
        subject=f"Yemen Water MIS - تقرير KPI الأسبوعي {today()}",
        message=html
    )


def _calculate_authority_kpis(authority_name):
    """Calculate KPI values for a given authority."""
    # Total billed this month
    total_billed = frappe.db.sql("""
        SELECT COALESCE(SUM(wb.total_amount), 0)
        FROM `tabWater Billing` wb
        JOIN `tabWater Connection` wc ON wb.connection = wc.name
        JOIN `tabWater Branch` br ON wc.branch = br.name
        WHERE br.parent_authority = %s
        AND MONTH(wb.billing_date) = MONTH(CURDATE())
        AND YEAR(wb.billing_date) = YEAR(CURDATE())
    """, authority_name)[0][0] or 0

    # Total collected (paid bills)
    total_collected = frappe.db.sql("""
        SELECT COALESCE(SUM(wb.total_amount), 0)
        FROM `tabWater Billing` wb
        JOIN `tabWater Connection` wc ON wb.connection = wc.name
        JOIN `tabWater Branch` br ON wc.branch = br.name
        WHERE br.parent_authority = %s
        AND wb.status = 'Paid'
        AND MONTH(wb.billing_date) = MONTH(CURDATE())
    """, authority_name)[0][0] or 0

    collection_rate = (flt(total_collected) / flt(total_billed) * 100) if total_billed else 0

    return {
        "total_billed":     flt(total_billed),
        "total_collected":  flt(total_collected),
        "collection_rate":  round(collection_rate, 2),
        "nrw_percent":      0.0,  # Will be populated when NRW data is tracked
    }


def _record_kpi_snapshot(authority_name, kpis):
    """Saves a daily KPI snapshot for historical trending."""
    frappe.get_doc({
        "doctype":       "MIS Monitoring Log",
        "reference_doctype": "Water Authority",
        "reference_name":    authority_name,
        "event_type":    "KPI Snapshot",
        "event_data":    frappe.as_json(kpis),
        "logged_by":     "System",
        "logged_at":     now_datetime(),
    }).insert(ignore_permissions=True)
    frappe.db.commit()


def _create_monitoring_event(authority, event, value, threshold, severity):
    """Creates an alert-linked monitoring event."""
    frappe.get_doc({
        "doctype":       "MIS Monitoring Log",
        "reference_doctype": "Water Authority",
        "reference_name":    authority,
        "event_type":    event,
        "event_data":    frappe.as_json({"value": value, "threshold": threshold, "severity": severity}),
        "logged_by":     "System",
        "logged_at":     now_datetime(),
    }).insert(ignore_permissions=True)
    frappe.db.commit()
