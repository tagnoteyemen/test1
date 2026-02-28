
// ============================================================
// Yemen Water MIS - Billing & Subscriber Frontend
// Covers: Auto-calculation, quick meter entry, payment dialog,
//         subscriber dashboard, revenue charts
// ============================================================

frappe.provide("yemen_water_mis.billing");

// ============================================================
// WATER BILLING FORM CONTROLLER
// ============================================================
frappe.ui.form.on("Water Billing", {

    // --- On form load ---
    onload(frm) {
        frm.set_query("meter_reading", () => ({
            filters: { connection: frm.doc.connection }
        }));
    },

    refresh(frm) {
        // Add action buttons
        if (!frm.is_new()) {
            if (frm.doc.status === "Unpaid" || frm.doc.status === "Partially Paid" || frm.doc.status === "Overdue") {
                frm.add_custom_button("💳 تسجيل دفعة", () => {
                    yemen_water_mis.billing.show_payment_dialog(frm);
                }, "إجراءات");
            }

            frm.add_custom_button("🖨️ طباعة الفاتورة", () => {
                frappe.set_route("print", "Water Billing", frm.doc.name);
            }, "إجراءات");

            frm.add_custom_button("📊 سجل المشترك", () => {
                frappe.set_route("List", "Water Billing", { connection: frm.doc.connection });
            }, "إجراءات");
        }

        // Show billing summary strip
        yemen_water_mis.billing.render_bill_summary_strip(frm);
    },

    // --- Auto-calc when readings change ---
    current_reading(frm) { frm.trigger("_recalc"); },
    previous_reading(frm) { frm.trigger("_recalc"); },
    unit_price(frm) { frm.trigger("_recalc"); },
    discount_percent(frm) { frm.trigger("_recalc"); },
    tax_percent(frm) { frm.trigger("_recalc"); },
    fixed_charge(frm) { frm.trigger("_recalc"); },

    _recalc(frm) {
        const curr = frm.doc.current_reading || 0;
        const prev = frm.doc.previous_reading || 0;
        const consumption = curr - prev;

        if (consumption < 0) {
            frappe.show_alert({
                message: "⚠️ القراءة الحالية أقل من السابقة!",
                indicator: "red"
            }, 4);
            return;
        }

        frm.set_value("consumption", consumption);

        // Tiered calculation (matches Python logic)
        let base = 0;
        if (frm.doc.tariff_type === "Tiered") {
            base = yemen_water_mis.billing.calc_tiered(consumption);
        } else {
            base = consumption * (frm.doc.unit_price || 0);
        }

        const fixed = frm.doc.fixed_charge || 0;
        const disc_pct = frm.doc.discount_percent || 0;
        const tax_pct = frm.doc.tax_percent || 0;

        const disc = (base * disc_pct) / 100;
        const taxable = base - disc + fixed;
        const tax = (taxable * tax_pct) / 100;
        const total = taxable + tax;

        frm.set_value("base_amount", base.toFixed(2));
        frm.set_value("discount_amount", disc.toFixed(2));
        frm.set_value("tax_amount", tax.toFixed(2));
        frm.set_value("total_amount", total.toFixed(2));
        frm.set_value("outstanding_amount", (total - (frm.doc.paid_amount || 0)).toFixed(2));
    },

    // --- Auto-fill from meter reading ---
    meter_reading(frm) {
        if (frm.doc.meter_reading) {
            frappe.db.get_doc("Water Meter Reading", frm.doc.meter_reading).then(doc => {
                frm.set_value("previous_reading", doc.previous_reading);
                frm.set_value("current_reading", doc.current_reading);
                frm.set_value("reading_month", doc.reading_month);
                frm.set_value("billing_year", doc.reading_year);
            });
        }
    },

    // --- Auto fill from connection ---
    connection(frm) {
        if (frm.doc.connection) {
            frappe.db.get_doc("Water Connection", frm.doc.connection).then(conn => {
                frm.set_value("unit_price", conn.unit_price || 150);
                frm.set_value("fixed_charge", conn.fixed_charge || 0);
                frm.set_value("tariff_type", conn.tariff_type || "Tiered");
            });
        }
    }
});


// ============================================================
// WATER METER READING FORM CONTROLLER
// ============================================================
frappe.ui.form.on("Water Meter Reading", {

    refresh(frm) {
        if (!frm.is_new() && !frm.doc.anomaly) {
            frm.add_custom_button("📄 إنشاء فاتورة", () => {
                frappe.new_doc("Water Billing", {
                    connection: frm.doc.connection,
                    meter_reading: frm.doc.name,
                    previous_reading: frm.doc.previous_reading,
                    current_reading: frm.doc.current_reading,
                    reading_month: frm.doc.reading_month,
                    billing_year: frm.doc.reading_year,
                });
            });
        }
    },

    current_reading(frm) {
        const consumption = (frm.doc.current_reading || 0) - (frm.doc.previous_reading || 0);
        frm.set_value("consumption", consumption);
        if (consumption > 300) {
            frappe.show_alert({ message: "⚠️ استهلاك مرتفع جداً!", indicator: "orange" }, 5);
        }
    }
});


// ============================================================
// HELPERS
// ============================================================

// Tiered tariff calculation (mirrors Python)
yemen_water_mis.billing.TARIFF_BLOCKS = [
    { max: 5, rate: 100 },
    { max: 15, rate: 150 },
    { max: 30, rate: 200 },
    { max: 9999, rate: 300 },
];

yemen_water_mis.billing.calc_tiered = function (m3) {
    let amount = 0, remaining = m3, prev = 0;
    for (const block of yemen_water_mis.billing.TARIFF_BLOCKS) {
        const size = block.max - prev;
        if (remaining <= 0) break;
        const units = Math.min(remaining, size);
        amount += units * block.rate;
        remaining -= units;
        prev = block.max;
    }
    return amount;
};


// Payment dialog
yemen_water_mis.billing.show_payment_dialog = function (frm) {
    const outstanding = frm.doc.outstanding_amount || frm.doc.total_amount || 0;
    const d = new frappe.ui.Dialog({
        title: `💳 تسجيل دفعة - ${frm.doc.name}`,
        fields: [
            {
                fieldtype: "HTML", options: `
                <div style="background:linear-gradient(135deg,#2E86AB,#1a5f7a);
                            color:#fff;border-radius:12px;padding:16px;margin-bottom:16px;text-align:center;">
                    <div style="font-size:12px;opacity:0.8">المبلغ المتبقي</div>
                    <div style="font-size:28px;font-weight:700">${outstanding.toLocaleString()} ريال</div>
                </div>`
            },
            {
                fieldtype: "Currency", fieldname: "amount",
                label: "المبلغ المدفوع", default: outstanding, reqd: 1
            },
            {
                fieldtype: "Select", fieldname: "payment_method",
                label: "طريقة الدفع",
                options: "Cash\nBank Transfer\nMobile Money\nCheck", reqd: 1
            },
            { fieldtype: "Data", fieldname: "reference_number", label: "رقم الإيصال" },
            { fieldtype: "Small Text", fieldname: "notes", label: "ملاحظات" },
        ],
        primary_action_label: "✅ تأكيد الدفع",
        primary_action(vals) {
            frappe.call({
                method: "frappe.client.insert",
                args: {
                    doc: {
                        doctype: "Water Payment",
                        bill: frm.doc.name,
                        connection: frm.doc.connection,
                        payment_date: frappe.datetime.get_today(),
                        amount: vals.amount,
                        payment_method: vals.payment_method,
                        reference_number: vals.reference_number || "",
                        notes: vals.notes || "",
                    }
                },
                callback(r) {
                    if (r.message) {
                        // Submit the payment
                        frappe.call({
                            method: "frappe.client.submit",
                            args: { doc: r.message },
                            callback() {
                                d.hide();
                                frm.reload_doc();
                                frappe.show_alert({
                                    message: `✅ تم تسجيل دفعة ${vals.amount.toLocaleString()} ريال بنجاح`,
                                    indicator: "green"
                                }, 5);
                            }
                        });
                    }
                }
            });
        }
    });
    d.show();
};


// Billing summary strip (shown inside billing form)
yemen_water_mis.billing.render_bill_summary_strip = function (frm) {
    if (frm.is_new()) return;
    const doc = frm.doc;
    const html = `
    <div class="mis-bill-summary">
        <div class="mis-bill-card total">
            <div class="card-icon">💰</div>
            <div class="card-value">${(doc.total_amount || 0).toLocaleString()}</div>
            <div class="card-label">إجمالي الفاتورة (ريال)</div>
        </div>
        <div class="mis-bill-card paid">
            <div class="card-icon">✅</div>
            <div class="card-value">${(doc.paid_amount || 0).toLocaleString()}</div>
            <div class="card-label">المدفوع</div>
        </div>
        <div class="mis-bill-card overdue">
            <div class="card-icon">⏳</div>
            <div class="card-value">${(doc.outstanding_amount || 0).toLocaleString()}</div>
            <div class="card-label">المتبقي</div>
        </div>
        <div class="mis-bill-card pending">
            <div class="card-icon">💧</div>
            <div class="card-value">${(doc.consumption || 0).toFixed(1)}</div>
            <div class="card-label">الاستهلاك (م³)</div>
        </div>
    </div>`;

    frm.get_field("sec_calc").$wrapper.prepend(html);
};
