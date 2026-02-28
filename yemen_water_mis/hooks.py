
# ============================================================
# Yemen Water MIS - Advanced Base System Hooks (Extended)
# ============================================================

app_name = "yemen_water_mis"
app_title = "Yemen Water MIS"
app_publisher = "UWSS-PMU Aden / UNOPS"
app_description = "Integrated MIS for LWSCs in Yemen"
app_email = "admin@uwss-pmu-aden.org"
app_license = "MIT"
app_icon = "octicon octicon-database"
app_color = "#2E86AB"
app_logo_url = "/assets/yemen_water_mis/images/logo.png"

# ----------------------------------------------------------
# WEBSITE / PWA (Mobile, Desktop, Web access)
# ----------------------------------------------------------
website_context = {
    "favicon":      "/assets/yemen_water_mis/images/favicon.ico",
    "splash_image": "/assets/yemen_water_mis/images/splash.png",
}

# ----------------------------------------------------------
# ASSETS (CSS / JS)
# ----------------------------------------------------------
app_include_css = [
    "/assets/yemen_water_mis/css/base_system.css",
    "/assets/yemen_water_mis/css/themes.css",
    "/assets/yemen_water_mis/css/billing/billing.css",
    "/assets/yemen_water_mis/css/gis/gis_viewer.css",
    "/assets/yemen_water_mis/css/tomms/tomms.css",
]
app_include_js = [
    "/assets/yemen_water_mis/js/base_system.js",
    "/assets/yemen_water_mis/js/theme_manager.js",
    "/assets/yemen_water_mis/js/window_manager.js",
    "/assets/yemen_water_mis/js/notification_manager.js",
    "/assets/yemen_water_mis/js/chat_manager.js",
    "/assets/yemen_water_mis/js/quick_access.js",
    "/assets/yemen_water_mis/js/billing/billing.js",
    "/assets/yemen_water_mis/js/gis/gis_viewer.js",
    "/assets/yemen_water_mis/js/tomms/tomms.js",
    "/assets/yemen_water_mis/js/tomms/distribution.js",
    "/assets/yemen_water_mis/js/tomms/distribution_area.js",
    "/assets/yemen_water_mis/js/operation/operation.js",
    "/assets/yemen_water_mis/js/dashboard/dashboard.js",
    "/assets/yemen_water_mis/js/maintenance/maintenance.js",
    "/assets/yemen_water_mis/js/laboratory/laboratory.js",
]

# ----------------------------------------------------------
# SCHEDULER EVENTS
# ----------------------------------------------------------
scheduler_events = {
    "daily": [
        "yemen_water_mis.laboratory.lab_engine.get_periodic_reminders"
    ],
    "hourly": [
        "yemen_water_mis.dashboard.dashboard_engine.sync_to_mobile_staff"
    ]
}

# ----------------------------------------------------------
# PERMISSION SYSTEM
# ----------------------------------------------------------
has_permission = {
    "Water Authority":  "yemen_water_mis.base.permissions.authority_permission",
    "Water Branch":     "yemen_water_mis.base.permissions.branch_permission",
    "Water Billing":    "yemen_water_mis.base.permissions.billing_permission",
    "Water Connection": "yemen_water_mis.base.permissions.connection_permission",
    "MIS Workflow":     "yemen_water_mis.base.permissions.workflow_permission",
    "MIS Alert":        "yemen_water_mis.base.permissions.alert_permission",
}

# Query-based row-level permission (hides rows the user can't see)
permission_query_conditions = {
    "Water Billing":    "yemen_water_mis.base.permissions.billing_query",
    "Water Connection": "yemen_water_mis.base.permissions.connection_query",
}

# ----------------------------------------------------------
# SCHEDULED TASKS (Maintenance, Closing, Monitoring)
# ----------------------------------------------------------
scheduler_events = {
    "daily": [
        "yemen_water_mis.base.maintenance.daily_backup_reminder",
        "yemen_water_mis.base.maintenance.check_overdue_bills",
        "yemen_water_mis.base.monitoring.run_daily_kpi_check",
        "yemen_water_mis.base.alerts.dispatch_pending_alerts",
    ],
    "weekly": [
        "yemen_water_mis.base.maintenance.weekly_database_cleanup",
        "yemen_water_mis.base.monitoring.weekly_summary_report",
    ],
    "monthly": [
        "yemen_water_mis.base.maintenance.monthly_closing",
        "yemen_water_mis.base.maintenance.generate_monthly_report",
        "yemen_water_mis.base.versioning.archive_old_versions",
    ],
    "hourly": [
        "yemen_water_mis.base.monitoring.process_status_monitor",
        "yemen_water_mis.base.alerts.check_threshold_alerts",
    ],
}

# ----------------------------------------------------------
# DOCUMENT EVENTS
# ----------------------------------------------------------
doc_events = {
    # Water Core
    "Water Billing": {
        "validate":      "yemen_water_mis.doctype.water_billing.water_billing.validate",
        "on_submit":     "yemen_water_mis.doctype.water_billing.water_billing.on_submit",
        "on_cancel":     "yemen_water_mis.doctype.water_billing.water_billing.on_cancel",
    },
    "Water Connection": {
        "on_update":     "yemen_water_mis.doctype.water_connection.water_connection.on_update",
    },
    # User Management
    "User": {
        "before_save":   "yemen_water_mis.base.user_management.before_save_user",
        "on_trash":      "yemen_water_mis.base.user_management.on_delete_user",
        "after_insert":  "yemen_water_mis.base.user_management.on_new_user",
    },
    # Workflow & Process Events
    "MIS Workflow": {
        "on_update":     "yemen_water_mis.base.workflow_engine.on_workflow_update",
        "on_submit":     "yemen_water_mis.base.workflow_engine.on_workflow_submit",
    },
    # Versioning
    "MIS Process Version": {
        "before_insert": "yemen_water_mis.base.versioning.before_new_version",
    },
    # Alert System
    "MIS Alert": {
        "after_insert":  "yemen_water_mis.base.alerts.on_new_alert",
    },
    # TOMMS - Maintenance
    "Maintenance Order": {
        "on_submit":     "yemen_water_mis.tomms.tomms_engine.on_maintenance_submit",
    },
    "Lab Sample": {
        "on_update":     "yemen_water_mis.tomms.tomms_engine.on_lab_update",
    },
    "Water Loss Record": {
        "after_insert":  "yemen_water_mis.tomms.tomms_engine.on_loss_record_insert",
    },
}

# ----------------------------------------------------------
# BOOT SESSION (runs on every user login)
# ----------------------------------------------------------
boot_session = "yemen_water_mis.base.boot.boot_session"

# ----------------------------------------------------------
# FIXTURES (installed with the app)
# ----------------------------------------------------------
fixtures = [
    {"dt": "Role",              "filters": [["name", "like", "LWSC%"]]},
    {"dt": "Custom Field",      "filters": [["module", "=", "Yemen Water MIS"]]},
    {"dt": "Property Setter",   "filters": [["module", "=", "Yemen Water MIS"]]},
    {"dt": "Notification",      "filters": [["module", "=", "Yemen Water MIS"]]},
    {"dt": "Print Format",      "filters": [["module", "=", "Yemen Water MIS"]]},
    {"dt": "Report",            "filters": [["module", "=", "Yemen Water MIS"]]},
    {"dt": "Dashboard",         "filters": [["module", "=", "Yemen Water MIS"]]},
    "Fiscal Year",
]

# ----------------------------------------------------------
# JINJA (Report / Print helpers)
# ----------------------------------------------------------
jinja = {
    "methods": [
        "yemen_water_mis.base.jinja_helpers.get_authority_name",
        "yemen_water_mis.base.jinja_helpers.get_fiscal_quarter",
        "yemen_water_mis.base.jinja_helpers.calc_consumption",
        "yemen_water_mis.base.jinja_helpers.format_arabic_date",
    ]
}

# ----------------------------------------------------------
# OVERRIDE WHITELISTED METHODS (API endpoints)
# ----------------------------------------------------------
override_whitelisted_methods = {
    "frappe.desk.form.utils.get_pdf": "yemen_water_mis.base.pdf_override.get_mis_pdf",
}
