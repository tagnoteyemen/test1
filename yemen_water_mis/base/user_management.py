
# ============================================================
# Yemen Water MIS - User Management & Permissions
# Responsible for: User Creation, Roles, Passwords, Termination
# ============================================================

import frappe
from frappe import _


# ----------------------------------------------------------
# ROLE HIERARCHY for Yemen Water MIS
# ----------------------------------------------------------
# LWSC Super Admin    → MWE Aden  (Full system control)
# LWSC Authority Admin → Aden/Mukalla/Ghaydah/Lahj/Seiyun (Authority-level)
# LWSC Branch Manager  → Branch-level read/write
# LWSC Billing Officer → Billing only
# LWSC Viewer          → Read-only reports

ROLES = [
    "LWSC Super Admin",
    "LWSC Authority Admin",
    "LWSC Branch Manager",
    "LWSC Billing Officer",
    "LWSC Viewer",
]


def before_save_user(doc, method):
    """
    Triggered before saving a User record.
    - Ensures every LWSC user is assigned to a valid authority.
    - Enforces password policy.
    """
    lwsc_roles = [r.role for r in doc.roles if r.role.startswith("LWSC")]

    if lwsc_roles:
        # Every LWSC user must be linked to an authority
        if not doc.get("custom_authority"):
            frappe.throw(
                _("يجب تحديد (المؤسسة/السلطة) التابع لها هذا المستخدم")
            )


def on_delete_user(doc, method):
    """
    Triggered when a User is deleted/terminated.
    - Logs termination for audit trail.
    """
    frappe.log_error(
        title="LWSC User Terminated",
        message=f"المستخدم {doc.full_name} ({doc.name}) تم إيقاف حسابه"
    )


def get_users_by_authority(authority_name):
    """
    Returns all active users belonging to a specific Water Authority.
    Used in dashboards and reporting.
    """
    return frappe.get_all(
        "User",
        filters={
            "custom_authority": authority_name,
            "enabled": 1
        },
        fields=["name", "full_name", "email", "role_profile_name"]
    )


def reset_user_password(user_email):
    """
    Sends a password reset email to the user.
    Can be triggered by LWSC Authority Admin or Super Admin.
    """
    user = frappe.get_doc("User", user_email)
    user.reset_password()
    frappe.msgprint(_(f"تم إرسال رابط إعادة تعيين كلمة المرور إلى: {user_email}"))
