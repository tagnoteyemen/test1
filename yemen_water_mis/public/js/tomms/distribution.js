
// ============================================================
// Yemen Water MIS - Water Distribution Sub-System
// Covers: Distribution Scheduling, Multi-channel Notifications,
//         Maintenance Pre-checks, Stats calculation
// ============================================================

frappe.provide("yemen_water_mis.distribution");

// ============================================================
// DISTRIBUTION SCHEDULE FORM
// ============================================================
frappe.ui.form.on("Distribution Schedule", {

    refresh(frm) {
        if (!frm.is_new()) {

            // 1. Check for maintenance conflicts
            if (frm.doc.status === "Scheduled" || frm.doc.status === "Draft") {
                frm.add_custom_button("🔍 فحص جاهزية المنطقة", () => {
                    yemen_water_mis.distribution.check_readiness(frm);
                }, "إجراءات التوزيع");
            }

            // 2. Notify citizens
            if (frm.doc.status === "Scheduled") {
                frm.add_custom_button("📱 إرسال تنبيهات للمواطنين", () => {
                    yemen_water_mis.distribution.send_notifications(frm);
                }, "إجراءات التوزيع");
            }

            // 3. Start distribution log
            if (frm.doc.status === "Notified" || frm.doc.status === "Scheduled") {
                frm.add_custom_button("💧 بدء التوزيع الفعلي", () => {
                    frappe.new_doc("Water Distribution Log", {
                        schedule: frm.doc.name,
                        area: frm.doc.area,
                        start_time: frappe.datetime.now_datetime()
                    });
                }, "إجراءات التوزيع");
            }

            // 4. Compare Planned vs Actual
            if (frm.doc.status === "Completed") {
                frm.add_custom_button("📊 تقييم التوزيع (Planned vs Actual)", () => {
                    yemen_water_mis.distribution.evaluate_run(frm);
                }, "تقارير");
            }
        }
    },

    area(frm) {
        if (frm.doc.area) {
            // Suggest notification text
            const msg = `💧 تنبيه من مؤسسة المياه: سيتم ضخ المياه لمنطقة ${frm.doc.area} ابتداءً من ${frm.doc.planned_start || '--'}. يرجى التأكد من جاهزية الخزانات.`;
            frm.set_value("notification_msg", msg);
        }
    }
});

// ============================================================
// DISTRIBUTION LOG FORM
// ============================================================
frappe.ui.form.on("Water Distribution Log", {
    refresh(frm) {
        if (!frm.is_new() && !frm.doc.end_time) {
            frm.add_custom_button("⏹️ إيقاف التوزيع", () => {
                frm.set_value("end_time", frappe.datetime.now_datetime());
                frm.save();
            }).addClass("btn-danger");
        }
    },

    end_reading(frm) {
        const total = (frm.doc.end_reading || 0) - (frm.doc.start_reading || 0);
        frm.set_value("total_m3", total > 0 ? total : 0);
    }
});


// ============================================================
// HELPERS
// ============================================================

yemen_water_mis.distribution.check_readiness = function (frm) {
    frappe.call({
        method: "yemen_water_mis.distribution.distribution_engine.check_maintenance_conflict",
        args: { area_name: frm.doc.area },
        callback(r) {
            if (r.message.conflict) {
                let msg = `⚠️ يوجد بلاغات أو أوامر صيانة مفتوحة في منطقة <b>${frm.doc.area}</b>:<br><br>`;
                r.message.orders.forEach(o => {
                    msg += `• <a href="/app/maintenance-order/${o.name}">${o.name}</a>: ${o.description}<br>`;
                });
                msg += `<br><b>هل أنت متأكد من جدولة التوزيع في هذه المنطقة؟</b>`;

                frappe.confirm(msg, () => {
                    frm.set_value("status", "Scheduled");
                    frm.save();
                });
            } else {
                frappe.show_alert({ message: "✅ المنطقة جاهزة للتوزيع (لا توجد أعمال صيانة)", indicator: "green" });
                frm.set_value("status", "Scheduled");
                frm.save();
            }
        }
    });
};

yemen_water_mis.distribution.send_notifications = function (frm) {
    if (!frm.doc.notification_msg) {
        frappe.msgprint("يرجى كتابة نص التنبيه أولاً");
        return;
    }
    frappe.confirm(`سيتم إرسال تنبيهات لجميع المشتركين في منطقة <b>${frm.doc.area}</b>. هل أنت متأكد؟`, () => {
        frappe.call({
            method: "yemen_water_mis.distribution.distribution_engine.notify_distribution_scheduled",
            args: { schedule_id: frm.doc.name },
            callback(r) {
                if (r.message) {
                    frappe.msgprint(r.message.message);
                    frm.reload_doc();
                }
            }
        });
    });
};

yemen_water_mis.distribution.evaluate_run = function (frm) {
    // Show a summary dialog comparing planned duration vs actual
    const planned_mins = frappe.datetime.get_diff(frm.doc.planned_end, frm.doc.planned_start) * 24 * 60;
    const actual_mins = frappe.datetime.get_diff(frm.doc.actual_end, frm.doc.actual_start) * 24 * 60;

    const d = new frappe.ui.Dialog({
        title: "📊 تقييم تنفيذ التوزيع",
        fields: [
            {
                fieldtype: "HTML", options: `
                <table class="table table-bordered" style="font-size:13px">
                    <tr class="info"><th>المعيار</th><th>المخطط</th><th>الفعلي</th></tr>
                    <tr><td>البداية</td><td>${frm.doc.planned_start}</td><td>${frm.doc.actual_start || '--'}</td></tr>
                    <tr><td>النهاية</td><td>${frm.doc.planned_end}</td><td>${frm.doc.actual_end || '--'}</td></tr>
                    <tr><td>الكمية (م³)</td><td>${frm.doc.estimated_m3 || '--'}</td><td>${frm.doc.actual_m3 || '--'}</td></tr>
                    <tr><td>المدة (دقيقة)</td><td>${planned_mins}</td><td>${actual_mins || '--'}</td></tr>
                </table>
            `},
            { fieldtype: "Small Text", fieldname: "reason", label: "تبريرات الاختلاف (في حال وجوده)", default: frm.doc.variance_reason }
        ],
        primary_action_label: "💾 حفظ التقييم",
        primary_action(vals) {
            frm.set_value("variance_reason", vals.reason);
            frm.save();
            d.hide();
        }
    });
    d.show();
};
