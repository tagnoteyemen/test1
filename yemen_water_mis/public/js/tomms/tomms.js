// ============================================================
// Yemen Water MIS - TOMMS Frontend JavaScript
// Technical Operation & Maintenance Management System
// Covers: Wells dashboard, maintenance forms, lab results,
//         remote control panel, NRW monitoring, energy charts
// ============================================================

frappe.provide("yemen_water_mis.tomms");

// ============================================================
// NETWORK ASSET FORM
// ============================================================
frappe.ui.form.on("Network Asset", {
    refresh(frm) {
        if (!frm.is_new()) {
            // Schedule Maintenance
            frm.add_custom_button("🔧 جدولة صيانة", () => {
                yemen_water_mis.tomms.show_maintenance_dialog(frm.doc.name, frm.doc.asset_type);
            }, "إجراءات");

            // Remote Control (for pumps, valves, generators)
            const controllable = ["Pump", "Generator", "Valve"];
            if (controllable.some(t => frm.doc.asset_type?.includes(t))) {
                frm.add_custom_button("🎛️ تحكم عن بُعد", () => {
                    yemen_water_mis.tomms.show_remote_control(frm.doc.name, frm.doc.asset_type);
                }, "إجراءات");
            }

            // Show condition rating color
            const rating_colors = {
                Excellent: "#2ECC71", Good: "#2E86AB", Fair: "#F39C12",
                Poor: "#E67E22", Critical: "#E74C3C"
            };
            const rating = frm.doc.condition_rating;
            if (rating) {
                frm.get_field("condition_rating").$input?.css("color", rating_colors[rating] || "#333");
            }

            // Maintenance history indicator
            if (frm.doc.next_maintenance_date) {
                const days_left = frappe.datetime.get_diff(frm.doc.next_maintenance_date);
                const icon = days_left < 7 ? "🔴" : days_left < 30 ? "🟡" : "🟢";
                frm.set_intro(
                    `${icon} موعد الصيانة القادم: ${frm.doc.next_maintenance_date} (${days_left} يوم)`,
                    days_left < 7 ? "red" : days_left < 30 ? "orange" : "green"
                );
            }
        }
    }
});

// ============================================================
// WATER WELL FORM
// ============================================================
frappe.ui.form.on("Water Well", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button("📊 تسجيل قراءة يومية", () => {
                yemen_water_mis.tomms.show_well_reading_dialog(frm.doc.name, frm.doc.design_capacity_m3_day);
            });

            frm.add_custom_button("🔨 إنشاء أمر عمل (إنزال/رفع)", () => {
                frappe.new_doc("Well Work Order", {
                    well: frm.doc.name,
                    authority: frm.doc.authority
                });
            }, "صيانة وتشغيل");

            frm.add_custom_button("🌍 مزامنة مع الخريطة", () => {
                frappe.call({
                    method: "yemen_water_mis.tomms.tomms_engine.sync_wells_to_gis",
                    callback: (r) => {
                        if (r.message) frappe.show_alert({ message: r.message.message, indicator: "green" });
                    }
                });
            }, "GIS");

            // Pump control buttons
            frm.add_custom_button("▶️ تشغيل المضخة", () => {
                yemen_water_mis.tomms.remote_command(frm.doc.name, "START_PUMP");
            }, "تحكم عن بُعد");
            frm.add_custom_button("⏹️ إيقاف المضخة", () => {
                yemen_water_mis.tomms.remote_command(frm.doc.name, "STOP_PUMP");
            }, "تحكم عن بُعد");

            // Efficiency bar in form
            const eff = frm.doc.current_output_m3_day && frm.doc.design_capacity_m3_day
                ? Math.round(frm.doc.current_output_m3_day / frm.doc.design_capacity_m3_day * 100)
                : 0;
            const cls = eff >= 90 ? "bar-excellent" : eff >= 70 ? "bar-good" : eff >= 50 ? "bar-fair" : "bar-poor";
            const eff_html = `
                <div style="padding:12px 0">
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px">
                        <span>كفاءة الإنتاج</span>
                        <strong>${eff}%</strong>
                    </div>
                    <div class="tomms-progress">
                        <div class="tomms-progress-bar ${cls}" style="width:${eff}%"></div>
                    </div>
                </div>`;
            frm.get_field("sec_production").$wrapper?.find(".section-body").prepend(eff_html);
        }
    },

    current_output_m3_day(frm) {
        if (frm.doc.design_capacity_m3_day) {
            const eff = Math.round(flt(frm.doc.current_output_m3_day) / flt(frm.doc.design_capacity_m3_day) * 100);
            const label = eff >= 90 ? "ممتاز" : eff >= 70 ? "جيد" : eff >= 50 ? "متوسط" : "ضعيف";
            frappe.show_alert({ message: `كفاءة البئر: ${eff}% (${label})`, indicator: eff >= 70 ? "green" : "orange" }, 4);
        }
    }
});

// ============================================================
// MAINTENANCE ORDER FORM
// ============================================================
frappe.ui.form.on("Maintenance Order", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.status === "Scheduled") {
            frm.add_custom_button("✅ إغلاق الأمر", () => {
                const d = new frappe.ui.Dialog({
                    title: "إغلاق أمر الصيانة",
                    fields: [
                        { fieldtype: "Long Text", fieldname: "work_done", label: "الأعمال المنجزة", reqd: 1 },
                        { fieldtype: "Small Text", fieldname: "parts", label: "قطع الغيار المستخدمة" },
                        { fieldtype: "Float", fieldname: "labor_hrs", label: "ساعات العمل" },
                        { fieldtype: "Currency", fieldname: "parts_cost", label: "تكلفة قطع الغيار" },
                        { fieldtype: "Date", fieldname: "next_date", label: "موعد الصيانة القادمة" },
                    ],
                    primary_action_label: "✅ تأكيد الإغلاق",
                    primary_action(vals) {
                        frappe.call({
                            method: "yemen_water_mis.tomms.tomms_engine.complete_maintenance",
                            args: {
                                order_name: frm.doc.name,
                                work_done: vals.work_done,
                                parts_used: vals.parts || "",
                                next_maintenance_date: vals.next_date || ""
                            },
                            callback(r) {
                                if (r.message) {
                                    d.hide();
                                    frm.reload_doc();
                                    frappe.show_alert({ message: r.message.message, indicator: "green" }, 4);
                                }
                            }
                        });
                    }
                });
                d.show();
            });
        }

        // Auto-calculate total cost
        frm.trigger("_calc_cost");
    },

    labor_cost(frm) { frm.trigger("_calc_cost"); },
    parts_cost(frm) { frm.trigger("_calc_cost"); },
    _calc_cost(frm) {
        const total = flt(frm.doc.labor_cost) + flt(frm.doc.parts_cost);
        frm.set_value("total_cost", total);
    }
});

// ============================================================
// LAB SAMPLE FORM
// ============================================================
frappe.ui.form.on("Lab Sample", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.status === "Pending") {
            frm.add_custom_button("🧪 تقييم النتائج", () => {
                yemen_water_mis.tomms.evaluate_lab_sample(frm);
            });
        }

        // Show violation alert if failed
        if (frm.doc.status === "Violated") {
            frm.set_intro(`🚨 انتهاكات جودة المياه: ${frm.doc.violations}`, "red");
        } else if (frm.doc.status === "Passed") {
            frm.set_intro("✅ العينة مطابقة لمعايير الجودة", "green");
        }
    }
});

// ============================================================
// HELPER FUNCTIONS
// ============================================================

// Well reading dialog
yemen_water_mis.tomms.show_well_reading_dialog = function (well_name, design_cap) {
    const d = new frappe.ui.Dialog({
        title: `📊 تسجيل قراءة يومية - ${well_name}`,
        fields: [
            { fieldtype: "Float", fieldname: "output_m3", label: "الإنتاج اليومي (م³)", reqd: 1 },
            { fieldtype: "Float", fieldname: "fuel_liters", label: "الوقود المستهلك (لتر)" },
            { fieldtype: "Float", fieldname: "elec_kwh", label: "الكهرباء (كيلوواط/ساعة)" },
            { fieldtype: "Float", fieldname: "op_hours", label: "ساعات التشغيل" },
            { fieldtype: "Small Text", fieldname: "notes", label: "ملاحظات" },
        ],
        primary_action_label: "💾 حفظ القراءة",
        primary_action(vals) {
            const eff = design_cap ? Math.round(vals.output_m3 / design_cap * 100) : 0;
            frappe.call({
                method: "yemen_water_mis.tomms.tomms_engine.log_well_reading",
                args: {
                    well_name: well_name,
                    output_m3: vals.output_m3,
                    fuel_liters: vals.fuel_liters || 0,
                    electricity_kwh: vals.elec_kwh || 0,
                    notes: vals.notes || ""
                },
                callback(r) {
                    if (r.message) {
                        d.hide();
                        frappe.show_alert({
                            message: `✅ ${r.message.message} | كفاءة: ${eff}%`,
                            indicator: eff >= 70 ? "green" : "orange"
                        }, 5);
                    }
                }
            });
        }
    });
    d.show();
};

// Maintenance scheduling dialog
yemen_water_mis.tomms.show_maintenance_dialog = function (asset_name, asset_type) {
    const d = new frappe.ui.Dialog({
        title: `🔧 جدولة صيانة - ${asset_name}`,
        fields: [
            {
                fieldtype: "Select", fieldname: "mtype", label: "نوع الصيانة",
                options: "Preventive\nCorrective\nEmergency\nInspection\nReplacement", reqd: 1
            },
            { fieldtype: "Date", fieldname: "date", label: "تاريخ الصيانة", reqd: 1 },
            { fieldtype: "Link", fieldname: "tech", label: "الفني المسؤول", options: "User", reqd: 1 },
            { fieldtype: "Small Text", fieldname: "desc", label: "وصف العمل المطلوب" },
        ],
        primary_action_label: "📅 جدولة",
        primary_action(vals) {
            frappe.call({
                method: "yemen_water_mis.tomms.tomms_engine.schedule_maintenance",
                args: {
                    asset_name: asset_name,
                    maintenance_type: vals.mtype,
                    scheduled_date: vals.date,
                    assigned_to: vals.tech,
                    description: vals.desc || ""
                },
                callback(r) {
                    if (r.message) {
                        d.hide();
                        frappe.show_alert({ message: `✅ أمر الصيانة ${r.message.order_name} تم إنشاؤه`, indicator: "green" }, 4);
                    }
                }
            });
        }
    });
    d.show();
};

// Remote control panel
yemen_water_mis.tomms.show_remote_control = function (asset_name, asset_type) {
    const CMDS = {
        Pump: [["START_PUMP", "▶️ تشغيل المضخة", "start"], ["STOP_PUMP", "⏹️ إيقاف المضخة", "stop"]],
        Generator: [["START_GENERATOR", "▶️ تشغيل المولد", "start"], ["STOP_GENERATOR", "⏹️ إيقاف المولد", "stop"]],
        Valve: [["OPEN_VALVE", "🔓 فتح الصمام", "start"], ["CLOSE_VALVE", "🔒 إغلاق الصمام", "stop"]],
    };
    const type_key = Object.keys(CMDS).find(k => (asset_type || "").includes(k)) || "Pump";
    const cmds = CMDS[type_key] || CMDS["Pump"];

    const buttons_html = cmds.map(([cmd, label, cls]) => `
        <button class="tomms-remote-btn ${cls}"
                onclick="yemen_water_mis.tomms.remote_command('${asset_name}','${cmd}',this)">
            <span class="btn-icon">${label.split(" ")[0]}</span>
            ${label.split(" ").slice(1).join(" ")}
        </button>
    `).join("");

    frappe.msgprint({
        title: `🎛️ التحكم عن بُعد - ${asset_name}`,
        message: `
        <div class="tomms-remote-panel">
            <h4>🎛️ لوحة التحكم - ${asset_name}</h4>
            <div class="tomms-remote-grid">${buttons_html}</div>
            <div class="tomms-remote-status" id="rc-status">جاهز للإرسال...</div>
        </div>`,
        wide: true
    });
};

yemen_water_mis.tomms.remote_command = function (asset_name, command, btn_el) {
    frappe.call({
        method: "yemen_water_mis.tomms.tomms_engine.send_remote_command",
        args: { asset_name, command },
        callback(r) {
            const status = document.getElementById("rc-status");
            if (r.message && status) {
                status.innerHTML = `<strong>✅ ${r.message.message}</strong>`;
                status.style.color = "#2ECC71";
            }
        }
    });
};

// Lab evaluation
yemen_water_mis.tomms.evaluate_lab_sample = function (frm) {
    const results = {
        turbidity_ntu: frm.doc.turbidity_ntu,
        ph: frm.doc.ph,
        tds_mg_l: frm.doc.tds_mg_l,
        nitrate_mg_l: frm.doc.nitrate_mg_l,
        coliform_per100ml: frm.doc.coliform_per100ml,
        chlorine_mg_l: frm.doc.chlorine_mg_l,
    };

    frappe.call({
        method: "yemen_water_mis.tomms.tomms_engine.submit_lab_results",
        args: { sample_name: frm.doc.name, results_json: JSON.stringify(results) },
        callback(r) {
            if (r.message) {
                frm.reload_doc();
                frappe.msgprint({
                    title: r.message.status === "Passed" ? "✅ مقبولة" : "❌ مرفوضة",
                    message: r.message.message +
                        (r.message.violations?.length
                            ? "<br><br>الانتهاكات:<br>• " + r.message.violations.join("<br>• ")
                            : ""),
                    indicator: r.message.status === "Passed" ? "green" : "red"
                });
            }
        }
    });
};
