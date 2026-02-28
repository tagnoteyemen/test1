
# ============================================================
# Yemen Water MIS - Calculation Engine
# Covers: Value calculations for main and sub-systems
# ============================================================

import frappe
from frappe.utils import flt, cint


# ----------------------------------------------------------
# WATER BILLING CALCULATIONS
# ----------------------------------------------------------
def calc_water_bill(current_reading, previous_reading, unit_price,
                    fixed_charge=0, tax_percent=0, discount_percent=0):
    """
    Master calculation function for water billing.
    Returns a dict with itemized bill breakdown.
    """
    consumption     = flt(current_reading) - flt(previous_reading)
    if consumption < 0:
        frappe.throw("القراءة الحالية أقل من القراءة السابقة - يرجى المراجعة")

    base_amount     = flt(consumption) * flt(unit_price)
    discount_amount = flt(base_amount) * flt(discount_percent) / 100
    taxable_amount  = base_amount - discount_amount + flt(fixed_charge)
    tax_amount      = taxable_amount * flt(tax_percent) / 100
    total           = taxable_amount + tax_amount

    return {
        "consumption_m3":    round(consumption, 3),
        "base_amount":       round(base_amount, 2),
        "fixed_charge":      round(flt(fixed_charge), 2),
        "discount_amount":   round(discount_amount, 2),
        "tax_amount":        round(tax_amount, 2),
        "total_amount":      round(total, 2),
    }


# ----------------------------------------------------------
# TIERED PRICING (Block Tariff) - common in water utilities
# ----------------------------------------------------------
TARIFF_BLOCKS = [
    {"min": 0,   "max": 5,   "rate": 100},   # 0-5 m³ → 100 YER/m³
    {"min": 5,   "max": 15,  "rate": 150},   # 5-15 m³ → 150 YER/m³
    {"min": 15,  "max": 30,  "rate": 200},   # 15-30 m³ → 200 YER/m³
    {"min": 30,  "max": 9999,"rate": 300},   # >30 m³ → 300 YER/m³
]

def calc_tiered_bill(consumption_m3, tariff_blocks=None):
    """
    Calculate bill amount using block/tiered tariff structure.
    Allows overriding tariff blocks for per-authority pricing.
    """
    if tariff_blocks is None:
        tariff_blocks = TARIFF_BLOCKS

    amount    = 0.0
    remaining = flt(consumption_m3)

    for block in tariff_blocks:
        block_size = block["max"] - block["min"]
        if remaining <= 0:
            break
        units_in_block = min(remaining, block_size)
        amount        += units_in_block * block["rate"]
        remaining     -= units_in_block

    return round(amount, 2)


# ----------------------------------------------------------
# KPI & INDEX CALCULATIONS
# ----------------------------------------------------------
def calc_collection_rate(billed_amount, collected_amount):
    """Collection efficiency ratio for revenue KPI dashboards."""
    if not billed_amount:
        return 0.0
    return round((flt(collected_amount) / flt(billed_amount)) * 100, 2)


def calc_nrw(billed_volume_m3, produced_volume_m3):
    """
    Non-Revenue Water (NRW) percentage.
    Critical KPI for water utilities (target < 20%).
    """
    if not produced_volume_m3:
        return 0.0
    nrw = ((flt(produced_volume_m3) - flt(billed_volume_m3)) / flt(produced_volume_m3)) * 100
    return round(nrw, 2)


def calc_per_capita_consumption(total_m3, population):
    """Per capita daily water consumption (liters/person/day)."""
    if not population:
        return 0.0
    liters_per_day = (flt(total_m3) * 1000) / (flt(population) * 30)
    return round(liters_per_day, 2)


# ----------------------------------------------------------
# FISCAL / ACCOUNTING CALCULATIONS
# ----------------------------------------------------------
def calc_budget_variance(budget, actual):
    """Budget variance = Actual - Budget (negative = under-spend)."""
    return round(flt(actual) - flt(budget), 2)


def calc_budget_utilization(budget, actual):
    """Budget utilization percentage."""
    if not budget:
        return 0.0
    return round((flt(actual) / flt(budget)) * 100, 2)
