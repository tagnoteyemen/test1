
frappe.ui.form.on("Distribution Area", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button("📍 تحديد المشتركين في المنطقة", () => {
                yemen_water_mis.distribution.identify_subscribers(frm);
            }, "GIS");

            frm.add_custom_button("📉 تحديث إحصائيات الفاقد", () => {
                yemen_water_mis.distribution.refresh_stats(frm);
            }, "إحصائيات");
        }
    }
});

yemen_water_mis.distribution.identify_subscribers = function (frm) {
    frappe.call({
        method: "yemen_water_mis.distribution.distribution_engine.identify_subscribers_in_area",
        args: { area_name: frm.doc.name },
        callback(r) {
            if (r.message) {
                frappe.msgprint(`✅ تم التعرف على <b>${r.message.count}</b> مشترك ضمن حدود المنطقة إحداثياً.`);
                frm.reload_doc();
            }
        }
    });
};

yemen_water_mis.distribution.refresh_stats = function (frm) {
    frappe.call({
        method: "yemen_water_mis.distribution.distribution_engine.calculate_distribution_stats",
        args: { area_name: frm.doc.name },
        callback(r) {
            if (r.message) {
                frappe.show_alert({ message: "📈 تم تحديث الإحصائيات (الفاقد ونصيب الفرد)", indicator: "green" });
                frm.reload_doc();
            }
        }
    });
};
