
// ============================================================
// Yemen Water MIS - Window Manager
// Covers: Window display modes, quick access, startup window,
//         tab/separate/embedded view options
// ============================================================

frappe.provide("yemen_water_mis.window");

// ---- Window Display Modes ----
yemen_water_mis.window.MODES = {
    TAB: "tab",       // Opens in a browser tab
    MODAL: "modal",     // Opens as a modal overlay
    EMBEDDED: "embedded",  // Opens as a panel inside main window
    SIDEBAR: "sidebar",   // Opens in a right sidebar
};

// ---- Open any DocType in chosen mode ----
yemen_water_mis.window.open = function (doctype, docname, mode) {
    mode = mode || yemen_water_mis.window.getUserPreference("window_mode") || "tab";

    switch (mode) {
        case "tab":
            // Standard Frappe route (new tab)
            window.open(frappe.utils.get_form_link(doctype, docname), "_blank");
            break;

        case "modal":
            // Opens form in a dialog
            const d = new frappe.ui.Dialog({
                title: __(doctype),
                size: "large",
            });
            frappe.form.make_control({
                parent: d.body,
                df: { fieldtype: "HTML" },
                render_input: true,
            });
            d.show();
            break;

        case "embedded":
            // Embeds an iFrame inside the current page
            const container = document.getElementById("mis-embedded-window");
            if (container) {
                container.innerHTML = `
                    <iframe src="/app/${frappe.router.slug(doctype)}/${docname}"
                        style="width:100%;height:600px;border:none;border-radius:8px;"
                    ></iframe>`;
                container.style.display = "block";
            }
            break;

        case "sidebar":
            $(".mis-sidebar-window").html(`
                <div style="padding:16px">
                    <h5>${doctype} - ${docname || "جديد"}</h5>
                    <hr/>
                    <p style="color:#888">اضغط لفتح النموذج الكامل</p>
                    <a href="/app/${frappe.router.slug(doctype)}/${docname || "new"}"
                       class="btn btn-sm btn-primary">فتح</a>
                </div>
            `).slideDown(300);
            break;
    }
};

// ---- Startup Window: open preferred module on login ----
yemen_water_mis.window.openStartup = function () {
    const startup = localStorage.getItem("mis_startup_route");
    if (startup && frappe.session.user !== "Guest") {
        setTimeout(() => frappe.set_route(startup), 800);
    }
};

// ---- Quick Access Shortcuts (Ctrl+1..9) ----
const QUICK_ACCESS = [
    { key: "1", route: ["List", "Water Billing"], label: "فواتير المياه" },
    { key: "2", route: ["List", "Water Connection"], label: "المشتركون" },
    { key: "3", route: ["List", "Water Branch"], label: "الفروع" },
    { key: "4", route: ["List", "MIS Workflow"], label: "سير العمل" },
    { key: "5", route: ["query-report", "MIS Monthly Revenue Summary"], label: "تقرير الإيرادات" },
    { key: "6", route: ["Dashboard", "Water MIS Dashboard"], label: "لوحة التحكم" },
];

$(document).on("keydown", function (e) {
    if (!e.ctrlKey) return;
    const shortcut = QUICK_ACCESS.find(s => s.key === e.key);
    if (shortcut) {
        e.preventDefault();
        frappe.set_route(shortcut.route);
        frappe.show_alert({ message: `فتح: ${shortcut.label}`, indicator: "blue" }, 2);
    }
});

// ---- User Preference Helpers ----
yemen_water_mis.window.getUserPreference = function (key) {
    return localStorage.getItem(`mis_pref_${key}`);
};
yemen_water_mis.window.setUserPreference = function (key, val) {
    localStorage.setItem(`mis_pref_${key}`, val);
};

// Init on page load
$(document).ready(function () {
    yemen_water_mis.window.openStartup();
});
