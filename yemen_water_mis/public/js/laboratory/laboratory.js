
// ============================================================
// Yemen Water MIS - Laboratory Management System Frontend
// Covers: Sample registration, Result entry, Scheduling UI
// ============================================================

frappe.provide("yemen_water_mis.laboratory");

// ============================================================
// LAB SAMPLE FORM
// ============================================================
frappe.ui.form.on("Lab Sample", {
    refresh(frm) {
        if (!frm.is_new()) {
            // 1. Evaluate results button
            if (frm.doc.status === "Testing" || frm.doc.status === "Received") {
                frm.add_custom_button("🧬 تحليل النتائج واعتماد التقييم", () => {
                    yemen_water_mis.laboratory.evaluate(frm);
                }).addClass("btn-primary");
            }

            // 2. Fetch data from source (Well/Reservoir)
            if (!frm.doc.gis_latitude && frm.doc.reference_doc) {
                frm.add_custom_button("📍 جلب الإحداثيات من المصدر", () => {
                    yemen_water_mis.laboratory.fetch_source_coords(frm);
                });
            }

            // 3. Print Report
            frm.add_custom_button("📄 طباعة تقرير المختبر الرسمي", () => {
                frm.print_doc();
            }, "تقارير");
        }
    },

    sample_source(frm) {
        // Dynamic Link configuration
        const source_map = {
            "Well": "Water Well",
            "Reservoir": "Network Asset",
            "Network": "Network Asset",
            "Customer Connection": "Water Connection",
            "Treatment Plant": "Network Asset"
        };
        frm.set_value("sample_source_doctype", source_map[frm.doc.sample_source] || "Network Asset");
    }
});

// ============================================================
// LAB SAMPLING SCHEDULE FORM
// ============================================================
frappe.ui.form.on("Lab Sampling Schedule", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.status === "Pending") {
            frm.add_custom_button("🚀 إنشاء العينات آلياً", () => {
                yemen_water_mis.laboratory.generate_samples(frm);
            }).addClass("btn-success");
        }
    }
});

// ============================================================
// HELPERS
// ============================================================

yemen_water_mis.laboratory.evaluate = function (frm) {
    if (!frm.doc.test_elements || frm.doc.test_elements.length === 0) {
        frappe.msgprint("يرجى إدخال نتائج الفحص أولاً في جدول العناصر");
        return;
    }

    frappe.confirm("هل أنت متأكد من تحليل النتائج؟ سيتم مقارنة القيم بالمعايير العالمية وتحديث حالة العينة.", () => {
        frappe.call({
            method: "yemen_water_mis.laboratory.lab_engine.evaluate_lab_results",
            args: { sample_name: frm.doc.name },
            callback(r) {
                if (r.message) {
                    frappe.show_alert({
                        message: `✅ تم تحليل النتائج. تم رصد ${r.message.violations} انتهاك(ات).`,
                        indicator: r.message.violations > 0 ? "red" : "green"
                    });
                    frm.reload_doc();
                }
            }
        });
    });
};

yemen_water_mis.laboratory.fetch_source_coords = function (frm) {
    frappe.db.get_value(frm.doc.sample_source_doctype, frm.doc.reference_doc, ["gis_latitude", "gis_longitude"], (r) => {
        if (r && r.gis_latitude) {
            frm.set_value("gis_latitude", r.gis_latitude);
            frm.set_value("gis_longitude", r.gis_longitude);
            frappe.show_alert({ message: "✅ تم جلب الإحداثيات من المصدر", indicator: "green" });
        } else {
            frappe.msgprint("لم يتم العثور على إحداثيات للمصدر المختار");
        }
    });
};

yemen_water_mis.laboratory.generate_samples = function (frm) {
    frappe.call({
        method: "yemen_water_mis.laboratory.lab_engine.generate_samples_from_schedule",
        args: { schedule_id: frm.doc.name },
        callback(r) {
            if (r.message) {
                frappe.msgprint(r.message.message);
                frm.reload_doc();
            }
        }
    });
};
