
// ============================================================
// Yemen Water MIS - Maintenance & Complaint Management
// Covers: Customer Complaints, Team Tracking, GIS Analysis,
//         Network Maintenance Life-cycle
// ============================================================

frappe.provide("yemen_water_mis.maintenance");

// ============================================================
// CUSTOMER COMPLAINT FORM
// ============================================================
frappe.ui.form.on("Customer Complaint", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.status === "Open") {
            frm.add_custom_button("🔨 تحويل إلى أمر صيانة", () => {
                yemen_water_mis.maintenance.convert_to_order(frm);
            }).addClass("btn-primary");
        }

        // Show location on mini-map if coordinates exist
        if (frm.doc.gis_latitude && frm.doc.gis_longitude) {
            frm.get_field("sec_location").$wrapper.append(`
                <div id="complaint-map" style="height:200px; border-radius:8px; margin-top:10px;"></div>
            `);
            // Note: In a real app, you'd initialize a Leaflet map here
        }
    }
});

// ============================================================
// NETWORK ASSET FORM (AI & Maintenance)
// ============================================================
frappe.ui.form.on("Network Asset", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button("🤖 تنبؤ بالأعطال (AI)", () => {
                yemen_water_mis.maintenance.predict_risk(frm);
            }, "تحليل فني");
        }
    }
});

// ============================================================
// HELPERS
// ============================================================

yemen_water_mis.maintenance.convert_to_order = function (frm) {
    frappe.call({
        method: "yemen_water_mis.maintenance.maintenance_engine.convert_complaint_to_maintenance",
        args: { complaint_name: frm.doc.name },
        callback(r) {
            if (r.message && r.message.order_name) {
                frappe.msgprint({
                    title: "تم التحويل",
                    message: r.message.message,
                    indicator: "green"
                });
                frm.reload_doc();
            }
        }
    });
};

yemen_water_mis.maintenance.predict_risk = function (frm) {
    frappe.call({
        method: "yemen_water_mis.maintenance.maintenance_engine.predict_pipe_damage",
        args: { asset_name: frm.doc.name },
        callback(r) {
            const d = r.message;
            const color = d.risk_score > 0.7 ? "red" : d.risk_score > 0.4 ? "orange" : "green";

            frappe.msgprint({
                title: "🤖 توقع المختص الذكي",
                message: `
                    <div style="text-align:center">
                        <div style="font-size:32px; color:${color}; font-weight:bold">${Math.round(d.risk_score * 100)}%</div>
                        <div style="font-size:16px">${d.prediction}</div>
                        <hr>
                        <p>التوصية: <b>${d.recommendation}</b></p>
                    </div>
                `,
                wide: false
            });
        }
    });
};

// Team Real-time Tracking (Mock)
yemen_water_mis.maintenance.show_live_tracking = function (authority) {
    frappe.msgprint("📡 جاري الاتصال بنظام GPS لتتبع الفرق الميدانية في عدن...");
    // Logic to open Map View and show markers for Maintenance Team docs
};
