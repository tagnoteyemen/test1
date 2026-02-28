
// ============================================================
// Yemen Water MIS - TOMMS Technical Dashboard
// Covers: Real-time KPIs, Graphs, and Visualization
// ============================================================

frappe.provide("yemen_water_mis.dashboard");

// ============================================================
// WORKSHOP ENTRY FORM
// ============================================================
frappe.ui.form.on("Workshop Maintenance Entry", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button("📜 عرض السجل التاريخي للبئر", () => {
                frappe.set_route("List", "Water Well", { name: frm.doc.asset });
            }, "وثائق الأداء");
        }
    },

    parts_replaced_add(frm) { frm.trigger("calc_total"); },
    parts_replaced_remove(frm) { frm.trigger("calc_total"); },

    calc_total(frm) {
        let total = 0;
        (frm.doc.parts_replaced || []).forEach(d => {
            d.amount = flt(d.qty) * flt(d.unit_cost);
            total += d.amount;
        });
        frm.set_value("total_cost", total);
        frm.refresh_field("parts_replaced");
    }
});

// ============================================================
// DASHBOARD LOGIC
// ============================================================

yemen_water_mis.dashboard.render = function (wrapper, authority) {
    wrapper.innerHTML = `
        <div class="tomms-dashboard-v2" style="padding:20px;">
            <div class="row">
                <div class="col-md-3" id="kpi-productivity"></div>
                <div class="col-md-3" id="kpi-energy"></div>
                <div class="col-md-3" id="kpi-loss"></div>
                <div class="col-md-3" id="kpi-cost"></div>
            </div>
            <div class="row" style="margin-top:20px;">
                <div class="col-md-8">
                    <div class="card" style="padding:15px;">
                        <h5>📈 إنتاج المياه مقابل الفاقد (Trend)</h5>
                        <div id="chart-prod-loss" style="height:300px;"></div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card" style="padding:15px;">
                        <h5>⚡ معايير التشغيل اللحظية</h5>
                        <div id="gauges-technical" style="display:grid; grid-template-columns:1fr 1fr; gap:10px;"></div>
                    </div>
                </div>
            </div>
        </div>
    `;

    frappe.call({
        method: "yemen_water_mis.dashboard.dashboard_engine.get_technical_dashboard_data",
        args: { authority: authority },
        callback(r) {
            const data = r.message;
            // Render KPI Cards
            yemen_water_mis.dashboard.render_kpi("kpi-productivity", "الإنتاج", data.production.total_m3, "م³", "blue");
            yemen_water_mis.dashboard.render_kpi("kpi-energy", "كفاءة الطاقة", data.energy.specific_energy, "kWh/m³", "orange");
            yemen_water_mis.dashboard.render_kpi("kpi-loss", "نسبة الفاقد", data.production.loss_pct, "%", "red");
            yemen_water_mis.dashboard.render_kpi("kpi-cost", "تكاليف الصيانة", data.maintenance.total_expenditure, "YER", "green");

            // Render Chart
            new frappe.Chart("#chart-prod-loss", {
                data: {
                    labels: ["Jan", "Feb", "Mar", "Apr", "May"],
                    datasets: [
                        { name: "إنتاج", values: [100, 120, 115, 130, 125] },
                        { name: "فاقد", values: [30, 25, 35, 20, 28] }
                    ]
                },
                type: 'line',
                height: 250,
                colors: ['#2E86AB', '#E74C3C']
            });
        }
    });
};

yemen_water_mis.dashboard.render_kpi = function (id, label, value, unit, color) {
    $(`#${id}`).html(`
        <div class="kpi-box" style="background:#fff; border-top:4px solid ${color}; padding:15px; border-radius:8px; box-shadow:0 2px 8px rgba(0,0,0,0.1)">
            <div style="font-size:12px; color:#888;">${label}</div>
            <div style="font-size:24px; font-weight:bold; color:#333;">${value} <small style="font-size:12px">${unit}</small></div>
        </div>
    `);
};
