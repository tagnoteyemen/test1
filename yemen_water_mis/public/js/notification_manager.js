
// ============================================================
// Yemen Water MIS - Notification & Chat Manager
// Covers: Real-time notifications, staff chat with attachments,
//         alert display, chat documentation
// ============================================================

frappe.provide("yemen_water_mis.notifications");
frappe.provide("yemen_water_mis.chat");

// ============================================================
// NOTIFICATION MANAGER
// ============================================================

// Listen for real-time MIS alerts from the server
frappe.realtime.on("mis_alert", function (data) {
    const icons = {
        info: "ℹ️",
        warning: "⚠️",
        danger: "🚨",
        success: "✅"
    };
    const colors = {
        info: "blue",
        warning: "orange",
        danger: "red",
        success: "green"
    };

    // Show toast notification
    frappe.show_alert({
        message: `${icons[data.severity] || "🔔"} <strong>${data.title}</strong><br>${data.message}`,
        indicator: colors[data.severity] || "blue"
    }, 8);

    // Also log to notification bell
    yemen_water_mis.notifications.addToFeed(data);
});

yemen_water_mis.notifications.addToFeed = function (notification) {
    // Append to MIS notification feed (if the feed panel exists)
    const feed = document.getElementById("mis-notification-feed");
    if (!feed) return;

    const item = document.createElement("div");
    item.className = `mis-notif-item mis-notif-${notification.severity}`;
    item.innerHTML = `
        <div style="display:flex;justify-content:space-between;padding:8px 12px;
                    border-left:4px solid var(--mis-primary);margin-bottom:6px;
                    background:#fff;border-radius:6px;">
            <div>
                <strong>${notification.title}</strong><br/>
                <small>${notification.message}</small>
            </div>
            <small style="color:#aaa">${frappe.datetime.get_time(frappe.datetime.now_time())}</small>
        </div>`;
    feed.prepend(item);
};


// ============================================================
// CHAT MANAGER
// ============================================================

yemen_water_mis.chat.open = function (reference_doctype, reference_name) {
    const d = new frappe.ui.Dialog({
        title: `💬 محادثة - ${reference_name || reference_doctype}`,
        size: "large",
        fields: [
            {
                fieldtype: "HTML",
                fieldname: "chat_area",
                options: `<div id="mis-chat-messages" style="height:300px;overflow-y:auto;
                          padding:12px;border:1px solid #eee;border-radius:8px;
                          background:#f9f9f9;margin-bottom:10px;">
                          <p style="color:#aaa;text-align:center">جاري تحميل المحادثة...</p>
                          </div>`
            },
            { fieldtype: "Small Text", fieldname: "message", label: "الرسالة" },
            { fieldtype: "Attach", fieldname: "attachment", label: "مرفق (اختياري)" },
        ],
        primary_action_label: "إرسال",
        primary_action: function (vals) {
            if (!vals.message && !vals.attachment) {
                frappe.msgprint("يرجى كتابة رسالة أو إرفاق ملف");
                return;
            }
            frappe.call({
                method: "yemen_water_mis.base.chat_manager.send_message",
                args: {
                    reference_doctype: reference_doctype,
                    reference_name: reference_name || "",
                    message: vals.message || "",
                    attachment: vals.attachment || ""
                },
                callback: function (r) {
                    if (r.message === "ok") {
                        frappe.show_alert({ message: "تم إرسال الرسالة ✅", indicator: "green" }, 3);
                        yemen_water_mis.chat.loadMessages(reference_doctype, reference_name);
                    }
                }
            });
        }
    });
    d.show();

    // Load existing messages
    setTimeout(() => {
        yemen_water_mis.chat.loadMessages(reference_doctype, reference_name);
    }, 300);
};

yemen_water_mis.chat.loadMessages = function (doctype, docname) {
    frappe.call({
        method: "yemen_water_mis.base.chat_manager.get_messages",
        args: { reference_doctype: doctype, reference_name: docname || "" },
        callback: function (r) {
            const container = document.getElementById("mis-chat-messages");
            if (!container) return;
            const messages = r.message || [];
            if (!messages.length) {
                container.innerHTML = `<p style="color:#aaa;text-align:center">لا توجد رسائل بعد</p>`;
                return;
            }
            container.innerHTML = messages.map(m => `
                <div style="margin-bottom:10px;padding:8px 12px;
                            background:#fff;border-radius:8px;
                            border:1px solid #eee;">
                    <strong>${m.sender_name}</strong>
                    <small style="color:#aaa;float:${frappe.boot.lang === "ar" ? "left" : "right"}">
                        ${frappe.datetime.str_to_user(m.sent_at)}
                    </small>
                    <p style="margin:6px 0 0">${m.message}</p>
                    ${m.attachment ? `<a href="${m.attachment}" target="_blank">📎 مرفق</a>` : ""}
                </div>
            `).join("");
            container.scrollTop = container.scrollHeight;
        }
    });
};
