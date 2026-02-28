
# ============================================================
# Yemen Water MIS - GIS Module
# Geographic Information System Integration
# Supports: QGIS, Leaflet.js, GeoJSON, WMS/WFS, Geodatabase
# ============================================================

import frappe
from frappe import _
from frappe.utils import now_datetime, today
import json


# ----------------------------------------------------------
# LAYER TYPES SUPPORTED
# ----------------------------------------------------------
LAYER_TYPES = {
    "VECTOR": {
        "label": "Vector Layer (شبكات، نقاط، مناطق)",
        "formats": ["GeoJSON", "Shapefile", "KML", "GML"]
    },
    "RASTER": {
        "label": "Raster Layer (صور الأقمار الاصطناعية)",
        "formats": ["GeoTIFF", "PNG", "JPEG2000"]
    },
    "WMS": {
        "label": "WMS - Web Map Service (خادم الخرائط)",
        "formats": ["WMS 1.1", "WMS 1.3"]
    },
    "WFS": {
        "label": "WFS - Web Feature Service (ميزات الويب)",
        "formats": ["WFS 1.0", "WFS 2.0"]
    },
    "GEODATABASE": {
        "label": "Geodatabase (قاعدة بيانات جغرافية)",
        "formats": ["GeoPackage (.gpkg)", "PostGIS", "File GDB"]
    },
}

# Water network feature types for Yemen LWSCs
FEATURE_TYPES = {
    "PIPE_MAIN":       {"label": "خط رئيسي",         "color": "#2E86AB", "icon": "line"},
    "PIPE_SECONDARY":  {"label": "خط ثانوي",          "color": "#48CAE4", "icon": "line"},
    "PIPE_SERVICE":    {"label": "خط خدمة (توصيل)",   "color": "#90E0EF", "icon": "line"},
    "VALVE":           {"label": "صمام",               "color": "#F39C12", "icon": "point"},
    "PUMP_STATION":    {"label": "محطة ضخ",            "color": "#E74C3C", "icon": "point"},
    "RESERVOIR":       {"label": "خزان مياه",           "color": "#2ECC71", "icon": "polygon"},
    "SERVICE_AREA":    {"label": "منطقة خدمة",          "color": "#9B59B6", "icon": "polygon"},
    "METER_POINT":     {"label": "موقع عداد مشترك",    "color": "#1ABC9C", "icon": "point"},
    "WATER_SOURCE":    {"label": "مصدر مياه",           "color": "#3498DB", "icon": "point"},
    "BRANCH_OFFICE":   {"label": "مكتب فرع",           "color": "#E67E22", "icon": "point"},
}


# ----------------------------------------------------------
# GEODATABASE PROCESSING
# ----------------------------------------------------------
@frappe.whitelist()
def process_geodatabase(file_url, authority_name, layer_type="VECTOR"):
    """
    Processes an uploaded geodatabase file (GeoJSON/Shapefile/GeoPackage).
    Extracts features and stores them in the MIS GIS database.

    Args:
        file_url:       URL to the uploaded file
        authority_name: Target water authority
        layer_type:     VECTOR | RASTER | GEODATABASE
    """
    if layer_type not in LAYER_TYPES:
        frappe.throw(_("نوع الطبقة غير مدعوم"))

    # Create a GIS Layer record
    layer = frappe.get_doc({
        "doctype":        "GIS Layer",
        "layer_name":     f"{authority_name} - {layer_type} - {today()}",
        "authority":      authority_name,
        "layer_type":     layer_type,
        "source_file":    file_url,
        "status":         "Processing",
        "imported_at":    now_datetime(),
    })
    layer.insert(ignore_permissions=True)
    frappe.db.commit()

    # Process based on type
    if layer_type == "VECTOR":
        result = _process_geojson(file_url, layer.name, authority_name)
    elif layer_type == "RASTER":
        result = _process_raster(file_url, layer.name)
    else:
        result = _process_geodatabase_file(file_url, layer.name)

    # Update layer status
    frappe.db.set_value("GIS Layer", layer.name, {
        "status":          "Active",
        "feature_count":   result.get("count", 0),
        "processed_at":    now_datetime(),
    })
    frappe.db.commit()

    return {
        "layer_name":   layer.name,
        "feature_count": result.get("count", 0),
        "message":      f"تمت معالجة {result.get('count', 0)} عنصر جغرافي بنجاح"
    }


def _process_geojson(file_url, layer_name, authority_name):
    """Parses a GeoJSON file and stores features in GIS Feature table."""
    try:
        import urllib.request
        with urllib.request.urlopen(file_url) as f:
            geojson = json.load(f)

        count = 0
        features = geojson.get("features", [])
        for feature in features:
            props = feature.get("properties", {})
            geom  = feature.get("geometry", {})

            frappe.get_doc({
                "doctype":       "GIS Feature",
                "layer":         layer_name,
                "authority":     authority_name,
                "feature_type":  props.get("type", "PIPE_MAIN"),
                "feature_name":  props.get("name", f"Feature-{count+1}"),
                "geometry_type": geom.get("type", "Point"),
                "geometry_data": json.dumps(geom),
                "properties":    json.dumps(props),
            }).insert(ignore_permissions=True)
            count += 1

        frappe.db.commit()
        return {"count": count}
    except Exception as e:
        frappe.log_error(str(e), "GIS GeoJSON Processing Error")
        return {"count": 0}


def _process_raster(file_url, layer_name):
    """Registers a raster file reference for QGIS Portal display."""
    # Raster files are stored as references (actual processing done in QGIS)
    frappe.db.set_value("GIS Layer", layer_name, "raster_url", file_url)
    return {"count": 1}  # 1 raster layer


def _process_geodatabase_file(file_url, layer_name):
    """Registers a GeoPackage/GDB reference for QGIS connection."""
    frappe.db.set_value("GIS Layer", layer_name, "geodatabase_url", file_url)
    return {"count": 0}  # Count will be updated after QGIS imports


# ----------------------------------------------------------
# MIS <-> GIS DATA EXTRACTION
# Links MIS subscriber/pipe data to GIS geometry
# ----------------------------------------------------------
@frappe.whitelist()
def link_connection_to_gis(connection_name, latitude, longitude):
    """
    Links a Water Connection (subscriber/meter) to a GIS point.
    Called when field teams update meter locations.
    """
    frappe.db.set_value("Water Connection", connection_name, {
        "gis_latitude":  latitude,
        "gis_longitude": longitude,
        "gis_linked":    1,
    })

    # Create or update the GIS feature for this connection
    existing = frappe.db.exists("GIS Feature", {
        "reference_doctype": "Water Connection",
        "reference_name":    connection_name,
    })
    if existing:
        frappe.db.set_value("GIS Feature", existing, {
            "geometry_data": json.dumps({
                "type":        "Point",
                "coordinates": [float(longitude), float(latitude)]
            })
        })
    else:
        conn = frappe.get_doc("Water Connection", connection_name)
        frappe.get_doc({
            "doctype":            "GIS Feature",
            "authority":          conn.authority,
            "layer":              f"Meters-{conn.authority}",
            "feature_type":       "METER_POINT",
            "feature_name":       conn.subscriber_name,
            "geometry_type":      "Point",
            "geometry_data":      json.dumps({
                "type":        "Point",
                "coordinates": [float(longitude), float(latitude)]
            }),
            "reference_doctype":  "Water Connection",
            "reference_name":     connection_name,
        }).insert(ignore_permissions=True)

    frappe.db.commit()
    return {"message": "تم ربط الاشتراك بالخريطة بنجاح ✅"}


@frappe.whitelist()
def get_authority_map_data(authority_name=None):
    """
    Returns all GIS features for a water authority as GeoJSON FeatureCollection.
    Used by the Leaflet.js map viewer in the browser.
    """
    filters = {}
    if authority_name:
        filters["authority"] = authority_name

    features = frappe.get_all(
        "GIS Feature",
        filters=filters,
        fields=["feature_name", "feature_type", "geometry_type",
                "geometry_data", "properties", "reference_doctype", "reference_name"]
    )

    geojson_features = []
    for f in features:
        try:
            geom  = json.loads(f.geometry_data) if f.geometry_data else None
            props = json.loads(f.properties)    if f.properties   else {}
        except Exception:
            continue

        if not geom:
            continue

        feat_meta = FEATURE_TYPES.get(f.feature_type, {})
        props.update({
            "name":        f.feature_name,
            "type":        f.feature_type,
            "type_label":  feat_meta.get("label", f.feature_type),
            "color":       feat_meta.get("color", "#2E86AB"),
            "ref_doc":     f.reference_doctype,
            "ref_name":    f.reference_name,
        })

        geojson_features.append({
            "type":       "Feature",
            "geometry":   geom,
            "properties": props,
        })

    return {
        "type":     "FeatureCollection",
        "features": geojson_features
    }


@frappe.whitelist()
def get_qgis_connection_string(authority_name):
    """
    Returns QGIS connection parameters for a given authority's database.
    Used by field teams to connect QGIS Desktop to the GIS server.
    """
    # This would connect to the QGIS Server / PostGIS instance
    server_config = frappe.get_single("GIS Server Config")
    return {
        "host":      server_config.host,
        "port":      server_config.port or 5432,
        "database":  f"yemen_water_gis_{authority_name.lower().replace(' ', '_')}",
        "username":  server_config.db_user,
        "wms_url":   f"{server_config.wms_base_url}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities",
        "wfs_url":   f"{server_config.wfs_base_url}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities",
    }
