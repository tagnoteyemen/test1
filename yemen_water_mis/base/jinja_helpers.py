
# ============================================================
# Yemen Water MIS - Jinja Template Helpers
# For use in Print Formats, Reports, and Email Templates
# ============================================================

import frappe
from frappe.utils import getdate, nowdate


def get_authority_name(authority_id):
    """Returns the full name of a water authority by ID."""
    return frappe.db.get_value("Water Authority", authority_id, "authority_name") or authority_id


def get_fiscal_quarter(date=None):
    """Returns the fiscal quarter (Q1-Q4) for a given date."""
    if not date:
        date = nowdate()
    month = getdate(date).month
    if month <= 3:
        return "Q1"
    elif month <= 6:
        return "Q2"
    elif month <= 9:
        return "Q3"
    else:
        return "Q4"
