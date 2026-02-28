
# ============================================================
# Yemen Water MIS - Setup Script
# Runs automatically on: bench --site dev.localhost install-app yemen_water_mis
# Creates all base data: Roles, Companies, Fiscal Year, etc.
# ============================================================

import frappe
from frappe import _


def after_install():
    """Entry point: called automatically after app installation."""
    print("⏳ Setting up Yemen Water MIS base data...")
    create_roles()
    create_companies()
    create_fiscal_year()
    create_system_settings()
    print("✅ Yemen Water MIS setup complete!")


# ----------------------------------------------------------
def create_roles():
    """Create LWSC role hierarchy."""
    roles = [
        ("LWSC Super Admin",     "Full system control - MWE Aden"),
        ("LWSC Authority Admin", "Authority-level access"),
        ("LWSC Branch Manager",  "Branch-level read/write"),
        ("LWSC Billing Officer", "Billing module only"),
        ("LWSC Viewer",          "Read-only reports"),
    ]
    for role_name, desk_access in roles:
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({
                "doctype":      "Role",
                "role_name":    role_name,
                "desk_access":  1,
                "description":  desk_access,
            }).insert(ignore_permissions=True)
            print(f"  ✅ Role created: {role_name}")
    frappe.db.commit()


# ----------------------------------------------------------
def create_companies():
    """Create the 6 water authority companies."""
    companies = [
        ("MWE - Ministry of Water & Environment Aden",  "YER", "MWE Aden"),
        ("Aden LWSC",                                    "YER", "LWSC"),
        ("Al Mukalla LWSC",                              "YER", "LWSC"),
        ("Al Ghaydah LWSC",                              "YER", "LWSC"),
        ("Lahj LWSC",                                    "YER", "LWSC"),
        ("Seiyun LWSC",                                  "YER", "LWSC"),
    ]
    for company_name, currency, company_type in companies:
        if not frappe.db.exists("Company", company_name):
            frappe.get_doc({
                "doctype":           "Company",
                "company_name":      company_name,
                "default_currency":  currency,
                "country":           "Yemen",
                "abbr":              "".join([w[0] for w in company_name.split()[:3]]),
            }).insert(ignore_permissions=True)
            print(f"  ✅ Company created: {company_name}")
    frappe.db.commit()


# ----------------------------------------------------------
def create_fiscal_year():
    """Create the current fiscal year (Jan - Dec 2025)."""
    import datetime
    year = datetime.date.today().year
    fy_name = str(year)
    if not frappe.db.exists("Fiscal Year", fy_name):
        frappe.get_doc({
            "doctype":          "Fiscal Year",
            "year":             fy_name,
            "year_start_date":  f"{year}-01-01",
            "year_end_date":    f"{year}-12-31",
        }).insert(ignore_permissions=True)
        print(f"  ✅ Fiscal Year created: {fy_name}")
    frappe.db.commit()


# ----------------------------------------------------------
def create_system_settings():
    """Configure base system settings for Yemen MIS."""
    settings = frappe.get_single("System Settings")
    settings.language          = "ar"
    settings.time_zone         = "Asia/Aden"
    settings.date_format       = "dd-mm-yyyy"
    settings.float_precision   = 2
    settings.currency_precision = 2
    settings.save(ignore_permissions=True)
    print("  ✅ System settings configured (Arabic, Aden timezone)")
    frappe.db.commit()
