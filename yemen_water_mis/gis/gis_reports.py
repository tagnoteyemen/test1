
# ============================================================
# Yemen Water MIS - GIS Reports & Map Generator
# Covers: All maps needed by LWSCs and MoWE
# ============================================================

import frappe
from frappe.utils import today, nowdate
import json


# Yemen's major LWSC cities bounding boxes (for zoom-to-authority)
AUTHORITY_BOUNDS = {
    "Aden LWSC":       {"lat": 12.7797, "lng": 45.0187, "zoom": 12},
    "Al Mukalla LWSC": {"lat": 14.5425, "lng": 49.1244, "zoom": 12},
    "Al Ghaydah LWSC": {"lat": 16.2136, "lng": 52.1826, "zoom": 12},
    "Lahj LWSC":       {"lat": 13.0579, "lng": 44.8822, "zoom": 12},
    "Seiyun LWSC":     {"lat": 15.9415, "lng": 48.7885, "zoom": 12},
    "MWE - Ministry of Water & Environment Aden": {"lat": 12.7797, "lng": 45.0187, "zoom": 10},
}

# Base map tile providers
BASE_MAPS = {
    "osm": {
        "label": "OpenStreetMap (افتراضي)",
        "url":   "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        "attribution": "© OpenStreetMap contributors"
    },
    "satellite": {
        "label": "Satellite (صور فضائية)",
        "url":   "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "attribution": "© Esri, Maxar, GeoEye"
    },
    "terrain": {
        "label": "Terrain (تضاريس)",
        "url":   "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
        "attribution": "© OpenTopoMap contributors"
    },
    "arabic": {
        "label": "Arabic OSM (عربي)",
        "url":   "https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
        "attribution": "© HOT OpenStreetMap"
    },
}


@frappe.whitelist()
def get_map_config(authority_name=None):
    """
    Returns full map configuration for the Leaflet.js viewer.
    Includes base maps, layer config, authority bounds.
    """
    center = AUTHORITY_BOUNDS.get(authority_name, {"lat": 15.5, "lng": 48.5, "zoom": 7})

    return {
        "center":     [center["lat"], center["lng"]],
        "zoom":       center["zoom"],
        "base_maps":  BASE_MAPS,
        "authority_bounds": AUTHORITY_BOUNDS,
        "feature_types": {
            k: {"label": v["label"], "color": v["color"], "icon": v["icon"]}
            for k, v in {
                "PIPE_MAIN":      {"label": "خط رئيسي",       "color": "#2E86AB", "icon": "line"},
                "PIPE_SECONDARY": {"label": "خط ثانوي",        "color": "#48CAE4", "icon": "line"},
                "PIPE_SERVICE":   {"label": "خط خدمة",        "color": "#90E0EF", "icon": "line"},
                "VALVE":          {"label": "صمام",            "color": "#F39C12", "icon": "point"},
                "PUMP_STATION":   {"label": "محطة ضخ",        "color": "#E74C3C", "icon": "point"},
                "RESERVOIR":      {"label": "خزان مياه",       "color": "#2ECC71", "icon": "polygon"},
                "SERVICE_AREA":   {"label": "منطقة خدمة",     "color": "#9B59B6", "icon": "polygon"},
                "METER_POINT":    {"label": "موقع عداد",      "color": "#1ABC9C", "icon": "point"},
                "WATER_SOURCE":   {"label": "مصدر مياه",      "color": "#3498DB", "icon": "point"},
                "BRANCH_OFFICE":  {"label": "مكتب فرع",       "color": "#E67E22", "icon": "point"},
            }.items()
        }
    }


@frappe.whitelist()
def generate_service_area_report(authority_name):
    """
    Generates a spatial service area report for an authority.
    Returns statistics for each service zone.
    """
    # Get all service area polygons for this authority
    service_areas = frappe.get_all(
        "GIS Feature",
        filters={"authority": authority_name, "feature_type": "SERVICE_AREA"},
        fields=["feature_name", "properties"]
    )

    report_data = []
    for area in service_areas:
        props = json.loads(area.properties) if area.properties else {}

        # Count active connections in this area
        area_connections = frappe.db.count(
            "Water Connection",
            {"authority": authority_name, "service_area": area.feature_name}
        ) if area.feature_name else 0

        # Count active billing in this area
        area_revenue = frappe.db.sql("""
            SELECT COALESCE(SUM(wb.total_amount), 0)
            FROM `tabWater Billing` wb
            JOIN `tabWater Connection` wc ON wb.connection = wc.name
            WHERE wc.authority = %s AND wc.service_area = %s
            AND wb.status = 'Paid'
            AND YEAR(wb.billing_date) = YEAR(CURDATE())
        """, [authority_name, area.feature_name])[0][0] or 0

        report_data.append({
            "area_name":       area.feature_name,
            "connections":     area_connections,
            "annual_revenue":  float(area_revenue),
            "population":      props.get("population", 0),
        })

    return {
        "authority":    authority_name,
        "generated_at": today(),
        "areas":        report_data,
        "total_connections": sum(r["connections"] for r in report_data),
        "total_revenue":     sum(r["annual_revenue"] for r in report_data),
    }


@frappe.whitelist()
def get_network_coverage_map(authority_name):
    """
    Returns pipe network GeoJSON to visualize pipeline coverage.
    Pipes are color-coded by type and diameter.
    """
    pipes = frappe.get_all(
        "GIS Feature",
        filters={
            "authority":    authority_name,
            "feature_type": ["in", ["PIPE_MAIN", "PIPE_SECONDARY", "PIPE_SERVICE"]]
        },
        fields=["feature_name", "feature_type", "geometry_data", "properties"]
    )

    features = []
    for pipe in pipes:
        try:
            geom  = json.loads(pipe.geometry_data)
            props = json.loads(pipe.properties) if pipe.properties else {}
        except Exception:
            continue

        color_map = {
            "PIPE_MAIN":      "#2E86AB",
            "PIPE_SECONDARY": "#48CAE4",
            "PIPE_SERVICE":   "#90E0EF"
        }

        props["stroke"]       = color_map.get(pipe.feature_type, "#888")
        props["stroke-width"] = 4 if pipe.feature_type == "PIPE_MAIN" else 2
        props["name"]         = pipe.feature_name

        features.append({
            "type":       "Feature",
            "geometry":   geom,
            "properties": props
        })

    return {"type": "FeatureCollection", "features": features}
