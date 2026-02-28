
# ============================================================
# Yemen Water MIS - Workflow Engine
# Covers: Process workflows, tasks, sequences, checklists,
#         approvals, versioning, and status monitoring
# ============================================================

import frappe
from frappe import _
from frappe.utils import now_datetime, today


def on_workflow_update(doc, method):
    """Triggered on every workflow document update."""
    _log_workflow_event(doc, "Updated")
    _check_workflow_conditions(doc)


def on_workflow_submit(doc, method):
    """Triggered when a workflow is submitted."""
    _advance_to_next_step(doc)
    _log_workflow_event(doc, "Submitted")


def _check_workflow_conditions(doc):
    """
    Evaluates checklist/conditions for current workflow step.
    If all conditions are met, automatically advances to next step.
    """
    if not doc.get("checklist"):
        return

    all_done = all(item.is_completed for item in doc.checklist)
    if all_done and doc.auto_advance:
        _advance_to_next_step(doc)


def _advance_to_next_step(doc):
    """
    Moves the workflow to the next step in the sequence.
    Notifies the responsible person/group.
    """
    steps = doc.get("steps", [])
    current_idx = None

    for i, step in enumerate(steps):
        if step.status == "In Progress":
            current_idx = i
            step.status = "Completed"
            step.completed_at = now_datetime()
            break

    # Move to next step
    if current_idx is not None and current_idx + 1 < len(steps):
        next_step = steps[current_idx + 1]
        next_step.status = "In Progress"
        next_step.started_at = now_datetime()
        doc.save(ignore_permissions=True)

        # Notify responsible person
        if next_step.get("responsible_user"):
            frappe.publish_realtime(
                event="mis_alert",
                message={
                    "type": "WORKFLOW_PENDING",
                    "title": "إجراء معلق يحتاج موافقتك",
                    "message": f"خطوة جديدة في سير العمل: {next_step.step_name}",
                    "severity": "info"
                },
                user=next_step.responsible_user
            )
    else:
        # Workflow fully completed
        doc.workflow_status = "Completed"
        doc.save(ignore_permissions=True)


def _log_workflow_event(doc, event_type):
    """Logs every workflow event for audit trail."""
    frappe.get_doc({
        "doctype":          "MIS Monitoring Log",
        "reference_doctype":"MIS Workflow",
        "reference_name":   doc.name,
        "event_type":       event_type,
        "event_data":       frappe.as_json({"status": doc.workflow_status}),
        "logged_by":        frappe.session.user,
        "logged_at":        now_datetime(),
    }).insert(ignore_permissions=True)
    frappe.db.commit()


def process_status_monitor():
    """
    Runs every hour.
    Checks all in-progress workflows and compares with KPIs/conditions.
    """
    in_progress = frappe.get_all(
        "MIS Workflow",
        filters={"workflow_status": "In Progress"},
        fields=["name", "due_date", "responsible_user"]
    )

    for wf in in_progress:
        if wf.due_date and wf.due_date < today():
            # Overdue workflow - escalate alert
            frappe.db.set_value("MIS Workflow", wf.name, "workflow_status", "Overdue")
            frappe.publish_realtime(
                event="mis_alert",
                message={
                    "type": "WORKFLOW_PENDING",
                    "title": "سير عمل متأخر",
                    "message": f"سير العمل {wf.name} تجاوز تاريخ الاستحقاق",
                    "severity": "danger"
                },
                user=wf.responsible_user or "Administrator"
            )
    frappe.db.commit()
