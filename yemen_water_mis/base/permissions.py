
# ============================================================
# Yemen Water MIS - Permission Control
# Ensures each user can ONLY access their own Authority/Branch
# ============================================================

import frappe


def authority_permission(doc, user):
    """
    Water Authority: Super Admin sees all, others see only their authority.
    """
    if "LWSC Super Admin" in frappe.get_roles(user):
        return True  # Full access
    user_doc = frappe.get_doc("User", user)
    return doc.name == user_doc.get("custom_authority")


def branch_permission(doc, user):
    """
    Water Branch: Branch Manager sees only their own branch.
    """
    if "LWSC Super Admin" in frappe.get_roles(user):
        return True
    if "LWSC Authority Admin" in frappe.get_roles(user):
        user_doc = frappe.get_doc("User", user)
        return doc.parent_authority == user_doc.get("custom_authority")
    user_doc = frappe.get_doc("User", user)
    return doc.name == user_doc.get("custom_branch")


def billing_permission(doc, user):
    """
    Billing Officer can only access billing records from their branch.
    """
    if "LWSC Super Admin" in frappe.get_roles(user):
        return True
    if "LWSC Billing Officer" in frappe.get_roles(user):
        user_doc = frappe.get_doc("User", user)
        connection = frappe.get_doc("Water Connection", doc.connection)
        return connection.branch == user_doc.get("custom_branch")
    return False


def connection_permission(doc, user):
    """
    Connections are visible within the same branch.
    """
    if "LWSC Super Admin" in frappe.get_roles(user):
        return True
    user_doc = frappe.get_doc("User", user)
    return doc.branch == user_doc.get("custom_branch")
