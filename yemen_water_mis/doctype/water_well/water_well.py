
import frappe
from frappe.model.document import Document
from frappe.utils import flt, today

class WaterWell(Document):
    def validate(self):
        self._calculate_performance()
        self._sync_gis_feature()

    def _calculate_performance(self):
        """Calculates production costs and efficiency."""
        # Cost per m3 calculation logic
        # Fetching latest energy consumption for this well
        consumption = frappe.get_all("Energy Consumption", 
            filters={"reference_type": "Water Well", "reference_name": self.name},
            fields=["output_m3", "fuel_liters", "electricity_kwh"],
            order_by="reading_date desc", limit=1)
        
        if consumption:
            c = consumption[0]
            # Assuming dummy costs for now, can be fetched from System Settings/Config
            fuel_rate = 1000  # YER per liter
            elec_rate = 200   # YER per kWh
            
            total_cost = (flt(c.fuel_liters) * fuel_rate) + (flt(c.electricity_kwh) * elec_rate)
            if flt(c.output_m3) > 0:
                self.m3_cost = total_cost / flt(c.output_m3)
            
            self.current_output_m3_day = c.output_m3

    def _sync_gis_feature(self):
        """Automatically updates or creates a GIS Feature for the well."""
        if not self.gis_latitude or not self.gis_longitude:
            return

        feature_name = f"WELL-{self.well_number or self.name}"
        
        # Check if feature exists
        exists = frappe.db.exists("GIS Feature", {"feature_name": feature_name})
        
        geometry = {
            "type": "Point",
            "coordinates": [flt(self.gis_longitude), flt(self.gis_latitude)]
        }
        
        properties = {
            "name": self.well_name,
            "type": "WATER_SOURCE",
            "authority": self.authority,
            "status": self.status
        }

        if exists:
            feat = frappe.get_doc("GIS Feature", {"feature_name": feature_name})
            feat.geometry_data = geometry
            feat.properties = properties
            feat.save(ignore_permissions=True)
        else:
            frappe.get_doc({
                "doctype": "GIS Feature",
                "feature_name": feature_name,
                "feature_type": "WATER_SOURCE",
                "authority": self.authority,
                "geometry_type": "Point",
                "geometry_data": geometry,
                "properties": properties,
                "reference_doctype": "Water Well",
                "reference_name": self.name
            }).insert(ignore_permissions=True)

@frappe.whitelist()
def export_well_data_to_excel(wells=None):
    """Helper to prepare well data for Excel export."""
    # Frappe has built-in Data Export, but we can provide a curated list
    if not wells:
        wells = frappe.get_all("Water Well", fields=["*"])
    return wells

@frappe.whitelist()
def import_well_data_from_excel(file_data):
    """Helper to import well data from Excel (Placeholder)."""
    # Logic to parse Excel and insert/update Water Well docs
    pass
