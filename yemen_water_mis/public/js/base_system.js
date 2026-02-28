
// ============================================================
// Yemen Water MIS - Base System JavaScript
// Covers: Search preferences, UI enhancements, Mobile detection
// ============================================================

frappe.provide("yemen_water_mis");

// ---- 1. SYSTEM BOOT: Inject Authority Info in UI ----
frappe.after_ajax(function () {
    if (frappe.boot && frappe.boot.yemen_water_mis) {
        const mis = frappe.boot.yemen_water_mis;

        // Show current authority in top navbar
        if (mis.authority) {
            $(".navbar-brand").after(
                `<span class="mis-authority-badge" style="
                    background:#2E86AB;color:#fff;padding:3px 10px;
                    border-radius:20px;font-size:12px;margin-right:8px;">
                    🏛️ ${mis.authority}
                </span>`
            );
        }

        // Show fiscal year in footer
        if (mis.fiscal_year) {
            $("footer").append(
                `<small style="color:#888;margin-right:10px;">
                    السنة المالية: ${mis.fiscal_year}
                </small>`
            );
        }
    }
});


// ---- 2. SEARCH: Quick search shortcut (Ctrl+K or Cmd+K) ----
$(document).on("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        // Opens Frappe's built-in awesome bar
        $(".awesome-bar input").focus();
    }
});


// ---- 3. ACCESS METHOD DETECTION ----
yemen_water_mis.detect_access_method = function () {
    const isMobile = /Mobi|Android|iPhone|iPad/i.test(navigator.userAgent);
    const method = isMobile ? "Mobile" : "Desktop";
    frappe.boot.yemen_water_mis = frappe.boot.yemen_water_mis || {};
    frappe.boot.yemen_water_mis.current_access = method;

    if (isMobile) {
        // Add a mobile banner for better UX
        $("body").prepend(
            `<div class="mis-mobile-banner">
                تعمل على الجهاز المحمول | Yemen Water MIS
            </div>`
        );
    }
    return method;
};

// Run detection on page load
$(document).ready(function () {
    yemen_water_mis.detect_access_method();
});


// ---- 4. LANGUAGE SWITCHER (Arabic / English) ----
yemen_water_mis.switch_language = function (lang) {
    frappe.call({
        method: "frappe.client.set_value",
        args: {
            doctype: "User",
            name: frappe.session.user,
            fieldname: "language",
            value: lang
        },
        callback: function () {
            frappe.msgprint(__("تم تغيير اللغة. سيتم تحديث الصفحة..."));
            setTimeout(() => location.reload(), 1500);
        }
    });
};


// ---- 5. USER PREFERENCE: Save last visited module ----
frappe.router.on("change", function () {
    const current_route = frappe.get_route_str();
    localStorage.setItem("mis_last_route", current_route);
});

// Restore last route on login (optional UX enhancement)
yemen_water_mis.restore_last_route = function () {
    const last = localStorage.getItem("mis_last_route");
    if (last && frappe.session.user !== "Guest") {
        frappe.set_route(last);
    }
};
