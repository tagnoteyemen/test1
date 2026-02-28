
# ============================================================
# Yemen Water MIS - Boot Session
# Injects base config into every user's session on login
# Covers: language, authority info, fiscal year, access method
# ============================================================

import frappe


def boot_session(bootinfo):
    """
    Runs on every user login.
    Injects MIS system config into the client-side session.
    """
    user = frappe.session.user

    # 1. Get user's assigned authority
    user_doc = frappe.db.get_value(
        "User", user,
        ["custom_authority", "custom_branch", "language"],
        as_dict=True
    )

    # 2. Inject Authority Info into boot
    bootinfo.yemen_water_mis = {
        "authority":       user_doc.get("custom_authority") if user_doc else None,
        "branch":          user_doc.get("custom_branch")    if user_doc else None,
        "system_name":     "Yemen Water MIS",
        "supervisor":      "UWSS-PMU Aden",
        "donor":           "World Bank",
        "executing_agency":"UNOPS",
        "app_version":     "1.0.0",
        "language":        user_doc.get("language", "ar")   if user_doc else "ar",
    }

    # 3. Inject current Fiscal Year
    fiscal_year = frappe.db.get_value(
        "Fiscal Year",
        {"disabled": 0},
        ["name", "year_start_date", "year_end_date"],
        as_dict=True
    )
    if fiscal_year:
        bootinfo.yemen_water_mis["fiscal_year"]       = fiscal_year.name
        bootinfo.yemen_water_mis["fiscal_year_start"] = str(fiscal_year.year_start_date)
        bootinfo.yemen_water_mis["fiscal_year_end"]   = str(fiscal_year.year_end_date)

    # 4. Detect access method (Mobile/Desktop/Web)
    # Frappe handles this natively on the client side via frappe.is_mobile
    bootinfo.yemen_water_mis["supported_access"] = ["Desktop", "Mobile", "Web"]
