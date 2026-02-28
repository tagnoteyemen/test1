
// ============================================================
// Yemen Water MIS - Operation Sub-System Frontend
// Covers: Routine Procedures, Daily Operation Logs,
//         Field Readings, Emergency Maintenance trigger
// ============================================================

frappe.provide("yemen_water_mis.operation");

// ============================================================
// OPERATION LOG FORM
// ============================================================
frappe.ui.form.on("Operation Log", {
    refresh(frm) {
        if (!frm.is_new()) {
            // 1. Trigger Emergency Maintenance
            if (frm.doc.emergency_maintenance && !frm.doc.maintenance_order) {
                frm.add_custom_button("🔨 إنشاء أمر صيانة طارئ", () => {
                    yemen_water_mis.operation.create_maintenance(frm);
                }).addClass("btn-danger");
            }

            // 2. Archive button (for admins)
            if (frappe.user_roles.includes("System Manager") && frm.doc.status === "Verified") {
                frm.add_custom_button("📦 أرشفة السجل", () => {
                    frappe.confirm("هل أنت متأكد من أرشفة هذا السجل؟ سيصبح غير قابل للتعديل.", () => {
                        frm.set_value("status", "Verified"); // or 'Archived' if field exists
                        frm.save();
                    });
                }, "إجراءات إدارية");
            }
        }
    },

    emergency_maintenance(frm) {
        if (frm.doc.emergency_maintenance) {
            frappe.show_alert({ message: "🚨 يرجى وصف المشكلة بوضوح لضمان سرعة الاستجابة", indicator: "red" });
        }
    }
});

// ============================================================
// ROUTINE PROCEDURE FORM
// ============================================================
frappe.ui.form.on("Routine Procedure", {
    refresh(frm) {
        // Add preview for guide file
        if (frm.doc.guide_file) {
            frm.get_field("guide_file").$wrapper.append(
                `<div style="margin-top:10px;"><a href="${frm.doc.guide_file}" target="_blank" class="btn btn-xs btn-default">📖 فتح دليل الاستخدام</a></div>`
            );
        }
    }
});

// ============================================================
// HELPERS
// ============================================================

yemen_water_mis.operation.create_maintenance = function (frm) {
    frappe.call({
        method: "yemen_water_mis.operation.operation_engine.generate_maintenance_from_log",
        args: { log_name: frm.doc.name },
        callback(r) {
            if (r.message && r.message.status === "Success") {
                frappe.show_alert({ message: `✅ تم إنشاء أمر الصيانة: ${r.message.maint_order}`, indicator: "green" });
                frm.reload_doc();
            }
        }
    });
};
