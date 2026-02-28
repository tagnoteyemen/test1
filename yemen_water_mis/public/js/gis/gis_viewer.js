
// ============================================================
// Yemen Water MIS - GIS Map Viewer (Leaflet.js)
// Covers: Interactive map, layer management, feature popups,
//         QGIS Portal integration, geodatabase import UI
// ============================================================

frappe.provide("yemen_water_mis.gis");

// ---- Leaflet CDN (loaded dynamically) ----
yemen_water_mis.gis.loadLeaflet = function (callback) {
    if (window.L) { callback(); return; }

    // Load Leaflet CSS
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
    document.head.appendChild(css);

    // Load Leaflet JS
    const script = document.createElement("script");
    script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    script.onload = callback;
    document.head.appendChild(script);
};


// ============================================================
// MAP VIEWER CLASS
// ============================================================
yemen_water_mis.gis.MapViewer = class {

    constructor(container_id, options = {}) {
        this.container_id = container_id;
        this.options = options;
        this.map = null;
        this.layers = {};
        this.base_maps = {};
        this.authority = options.authority || null;
        this.features_data = null;
    }

    // Initialize the map
    init() {
        yemen_water_mis.gis.loadLeaflet(() => {
            this._render_toolbar();
            this._create_map();
            this._load_base_maps();
            this._load_gis_data();
            this._render_legend();
        });
    }

    _render_toolbar() {
        const container = document.getElementById(this.container_id);
        if (!container || !container.parentNode) return;

        const toolbar = document.createElement("div");
        toolbar.className = "mis-gis-toolbar";
        toolbar.innerHTML = `
            <span style="font-weight:700;color:#2E86AB;">🗺️ خريطة المياه</span>
            <button class="btn-gis active" onclick="yemen_water_mis.gis._current?.showLayer('all')">الكل</button>
            <button class="btn-gis" onclick="yemen_water_mis.gis._current?.showLayer('PIPE_MAIN')">الخطوط الرئيسية</button>
            <button class="btn-gis" onclick="yemen_water_mis.gis._current?.showLayer('METER_POINT')">العدادات</button>
            <button class="btn-gis" onclick="yemen_water_mis.gis._current?.showLayer('PUMP_STATION')">محطات الضخ</button>
            <button class="btn-gis" onclick="yemen_water_mis.gis._current?.showLayer('RESERVOIR')">الخزانات</button>
            <button class="btn-gis" onclick="yemen_water_mis.gis._current?.exportMap()">📤 تصدير</button>
        `;

        // Also add stats bar above toolbar
        const stats = document.createElement("div");
        stats.className = "mis-gis-stats";
        stats.id = "mis-gis-stats-bar";
        stats.innerHTML = `
            <div class="mis-gis-stat-card">
                <div class="stat-value" id="gis-stat-pipes">-</div>
                <div class="stat-label">خطوط الأنابيب</div>
            </div>
            <div class="mis-gis-stat-card">
                <div class="stat-value" id="gis-stat-meters">-</div>
                <div class="stat-label">عدادات المشتركين</div>
            </div>
            <div class="mis-gis-stat-card">
                <div class="stat-value" id="gis-stat-valves">-</div>
                <div class="stat-label">صمامات وضخات</div>
            </div>
            <div class="mis-gis-stat-card">
                <div class="stat-value" id="gis-stat-areas">-</div>
                <div class="stat-label">مناطق الخدمة</div>
            </div>
        `;

        container.parentNode.insertBefore(stats, container);
        container.parentNode.insertBefore(toolbar, container);
        yemen_water_mis.gis._current = this;
    }

    _create_map() {
        // Default center: Yemen
        const center = this.options.center || [15.5527, 48.5164];
        const zoom = this.options.zoom || 7;

        this.map = L.map(this.container_id, {
            center: center,
            zoom: zoom,
            zoomControl: true,
            attributionControl: true,
        });
    }

    _load_base_maps() {
        const base_map_configs = {
            "OpenStreetMap": L.tileLayer(
                "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
                { attribution: "© OpenStreetMap contributors", maxZoom: 19 }
            ),
            "صور فضائية": L.tileLayer(
                "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                { attribution: "© Esri, Maxar", maxZoom: 19 }
            ),
            "تضاريس": L.tileLayer(
                "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
                { attribution: "© OpenTopoMap", maxZoom: 17 }
            ),
        };

        // Add default base map
        base_map_configs["OpenStreetMap"].addTo(this.map);

        // Add layer control
        L.control.layers(base_map_configs, {}, { position: "topleft" }).addTo(this.map);
        this.base_maps = base_map_configs;
    }

    _load_gis_data() {
        frappe.call({
            method: "yemen_water_mis.gis.gis_engine.get_authority_map_data",
            args: { authority_name: this.authority || "" },
            callback: (r) => {
                if (!r.message) return;
                this.features_data = r.message;
                this._render_geojson(r.message);
                this._update_stats(r.message);
            }
        });
    }

    _render_geojson(geojson) {
        if (!geojson || !geojson.features) return;

        const vm = this;
        const layer = L.geoJSON(geojson, {
            style: (feature) => ({
                color: feature.properties.color || "#2E86AB",
                weight: feature.properties["stroke-width"] || 3,
                opacity: 0.85,
                fillOpacity: 0.5,
            }),
            pointToLayer: (feature, latlng) => {
                return L.circleMarker(latlng, {
                    radius: 7,
                    fillColor: feature.properties.color || "#2E86AB",
                    color: "#fff",
                    weight: 2,
                    opacity: 1,
                    fillOpacity: 0.9,
                });
            },
            onEachFeature: (feature, layer) => {
                const p = feature.properties;
                layer.bindPopup(`
                    <div class="mis-gis-popup">
                        <h5>🔵 ${p.name || "عنصر"}</h5>
                        <table>
                            <tr><td><strong>النوع:</strong></td><td>${p.type_label || p.type}</td></tr>
                            ${p.ref_name ? `<tr><td><strong>مرتبط بـ:</strong></td>
                            <td><a href="/app/${(p.ref_doc || "").toLowerCase().replace(/ /g, "-")}/${p.ref_name}"
                                   target="_blank">${p.ref_name}</a></td></tr>` : ""}
                        </table>
                    </div>
                `);
            }
        }).addTo(this.map);

        this.layers["all"] = layer;
        if (geojson.features.length > 0) {
            this.map.fitBounds(layer.getBounds(), { padding: [30, 30] });
        }
    }

    _update_stats(geojson) {
        const counts = { pipes: 0, meters: 0, valves: 0, areas: 0 };
        (geojson.features || []).forEach(f => {
            const t = f.properties.type;
            if (["PIPE_MAIN", "PIPE_SECONDARY", "PIPE_SERVICE"].includes(t)) counts.pipes++;
            else if (t === "METER_POINT") counts.meters++;
            else if (["VALVE", "PUMP_STATION"].includes(t)) counts.valves++;
            else if (t === "SERVICE_AREA") counts.areas++;
        });
        const s = id => document.getElementById(id);
        if (s("gis-stat-pipes")) s("gis-stat-pipes").textContent = counts.pipes;
        if (s("gis-stat-meters")) s("gis-stat-meters").textContent = counts.meters;
        if (s("gis-stat-valves")) s("gis-stat-valves").textContent = counts.valves;
        if (s("gis-stat-areas")) s("gis-stat-areas").textContent = counts.areas;
    }

    _render_legend() {
        const container = document.getElementById(this.container_id);
        if (!container) return;

        const legend = document.createElement("div");
        legend.className = "mis-gis-legend";
        legend.innerHTML = `
            <h6>🗺️ مفتاح الخريطة</h6>
            <div class="mis-gis-legend-item"><div class="mis-gis-legend-line" style="background:#2E86AB"></div> خط رئيسي</div>
            <div class="mis-gis-legend-item"><div class="mis-gis-legend-line" style="background:#48CAE4"></div> خط ثانوي</div>
            <div class="mis-gis-legend-item"><div class="mis-gis-legend-color" style="background:#F39C12"></div> صمام</div>
            <div class="mis-gis-legend-item"><div class="mis-gis-legend-color" style="background:#E74C3C"></div> محطة ضخ</div>
            <div class="mis-gis-legend-item"><div class="mis-gis-legend-color" style="background:#2ECC71"></div> خزان مياه</div>
            <div class="mis-gis-legend-item"><div class="mis-gis-legend-color" style="background:#1ABC9C"></div> موقع عداد</div>
            <div class="mis-gis-legend-item"><div class="mis-gis-legend-color" style="background:#9B59B6"></div> منطقة خدمة</div>
        `;
        container.appendChild(legend);
    }

    showLayer(type) {
        if (!this.map || !this.features_data) return;
        if (this.layers["all"]) this.map.removeLayer(this.layers["all"]);

        let filtered = this.features_data;
        if (type !== "all") {
            filtered = {
                type: "FeatureCollection",
                features: this.features_data.features.filter(f => f.properties.type === type)
            };
        }
        this._render_geojson(filtered);
    }

    exportMap() {
        frappe.msgprint("يمكنك تصدير الخريطة عبر QGIS بالاتصال بـ WFS الخاص بالمؤسسة.");
    }
};


// ============================================================
// GIS PAGE - Frappe Page Definition
// ============================================================
frappe.pages["gis-map-viewer"] = frappe.pages["gis-map-viewer"] || {};

frappe.pages["gis-map-viewer"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper, title: "🗺️ خريطة شبكة المياه", single_column: true
    });

    // Authority filter
    const authority_field = page.add_field({
        fieldtype: "Link", fieldname: "authority",
        label: "المؤسسة", options: "Water Authority",
        change: function () {
            const auth = authority_field.get_value();
            if (viewer) viewer.authority = auth, viewer._load_gis_data();
        }
    });

    // Map container
    $(wrapper).find(".layout-main-section").html(`
        <div id="mis-map-viewer" class="mis-gis-map" style="height:550px;"></div>
    `);

    // Initialize map viewer
    var viewer = new yemen_water_mis.gis.MapViewer("mis-map-viewer", {
        center: [15.5527, 48.5164],
        zoom: 7,
    });
    viewer.init();
};
