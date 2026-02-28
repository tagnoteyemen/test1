
// ============================================================
// Yemen Water MIS - Theme Manager
// Covers: Colors, themes, per-user preferences
// ============================================================

frappe.provide("yemen_water_mis.theme");

// Available themes
yemen_water_mis.theme.THEMES = {
    "water_blue": {
        label: "أزرق المياه (افتراضي)",
        primary: "#2E86AB",
        secondary: "#1a5f7a",
        accent: "#A23B72",
        bg: "#F4F6F9",
    },
    "dark_mode": {
        label: "الوضع الداكن",
        primary: "#1a1a2e",
        secondary: "#16213e",
        accent: "#0f3460",
        bg: "#0d0d0d",
    },
    "desert_sand": {
        label: "الرمال الذهبية",
        primary: "#C68642",
        secondary: "#8B5E3C",
        accent: "#D4A853",
        bg: "#FDF6EC",
    },
    "green_nature": {
        label: "الأخضر الطبيعي",
        primary: "#2ECC71",
        secondary: "#27AE60",
        accent: "#1ABC9C",
        bg: "#F0FFF4",
    }
};

// Apply theme from user preference
yemen_water_mis.theme.apply = function (theme_key) {
    const theme = yemen_water_mis.theme.THEMES[theme_key];
    if (!theme) return;

    const root = document.documentElement;
    root.style.setProperty("--mis-primary", theme.primary);
    root.style.setProperty("--mis-secondary", theme.secondary);
    root.style.setProperty("--mis-accent", theme.accent);
    root.style.setProperty("--mis-bg", theme.bg);

    // Persist preference
    localStorage.setItem("mis_theme", theme_key);
    frappe.call({
        method: "yemen_water_mis.base.user_preferences.save_preference",
        args: { key: "theme", value: theme_key }
    });
};

// Load saved theme on boot
$(document).ready(function () {
    const saved = localStorage.getItem("mis_theme") || "water_blue";
    yemen_water_mis.theme.apply(saved);

    // Add theme switcher button to navbar
    $(".navbar-right").prepend(`
        <li class="dropdown mis-theme-dropdown">
            <a class="dropdown-toggle" data-toggle="dropdown" title="تغيير الثيم">
                🎨
            </a>
            <ul class="dropdown-menu dropdown-menu-right">
                <li class="dropdown-header">اختر ثيماً</li>
                ${Object.entries(yemen_water_mis.theme.THEMES).map(([k, v]) => `
                    <li><a href="#" onclick="yemen_water_mis.theme.apply('${k}'); return false;">
                        ${v.label}
                    </a></li>
                `).join("")}
            </ul>
        </li>
    `);
});
