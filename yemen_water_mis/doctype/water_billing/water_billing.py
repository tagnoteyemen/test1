
import frappe
from frappe import _
from frappe.utils import today, add_days, flt, cint
from yemen_water_mis.base.calculations import calc_water_bill, calc_tiered_bill


class WaterBilling(frappe.model.document.Document):

    def validate(self):
        self._fetch_connection_data()
        self._calculate_consumption()
        self._calculate_amounts()
        self._set_due_date()

    def _fetch_connection_data(self):
        """Fetch subscriber and billing settings from connection."""
        if self.connection:
            conn = frappe.get_doc("Water Connection", self.connection)
            if not self.unit_price:
                self.unit_price = conn.unit_price or 150
            if not self.fixed_charge:
                self.fixed_charge = conn.fixed_charge or 0
            if not self.tariff_type:
                self.tariff_type = conn.tariff_type or "Tiered"

    def _calculate_consumption(self):
        """Calculate m³ consumed."""
        curr = flt(self.current_reading)
        prev = flt(self.previous_reading)
        if curr < prev:
            frappe.throw(_("القراءة الحالية ({0}) أقل من القراءة السابقة ({1})").format(curr, prev))
        self.consumption = curr - prev

    def _calculate_amounts(self):
        """Calculate full bill breakdown."""
        if self.tariff_type == "Tiered":
            self.base_amount = calc_tiered_bill(self.consumption)
        else:
            self.base_amount = flt(self.consumption) * flt(self.unit_price)

        result = calc_water_bill(
            current_reading  = self.current_reading,
            previous_reading = self.previous_reading,
            unit_price       = self.unit_price,
            fixed_charge     = self.fixed_charge or 0,
            tax_percent      = self.tax_percent or 0,
            discount_percent = self.discount_percent or 0,
        )
        self.base_amount      = result["base_amount"]
        self.discount_amount  = result["discount_amount"]
        self.tax_amount       = result["tax_amount"]
        self.total_amount     = result["total_amount"]
        self.outstanding_amount = flt(self.total_amount) - flt(self.paid_amount or 0)

    def _set_due_date(self):
        """Auto-set due date to 30 days from billing date."""
        if self.billing_date and not self.due_date:
            self.due_date = add_days(str(self.billing_date), 30)

    def on_submit(self):
        """On submit, set status to Unpaid and create alert if large amount."""
        self.status = "Unpaid"
        self.save(ignore_permissions=True)

        if flt(self.total_amount) > 50000:
            frappe.publish_realtime(
                "mis_alert",
                {"type": "OVERDUE_BILL", "severity": "warning",
                 "title": "فاتورة بمبلغ كبير",
                 "message": f"فاتورة {self.name} بمبلغ {self.total_amount:,.0f} ريال"},
                user=frappe.session.user
            )

    def on_cancel(self):
        self.status = "Cancelled"


class WaterMeterReading(frappe.model.document.Document):

    def validate(self):
        self._fetch_previous_reading()
        self._calc_consumption()
        self._check_anomaly()

    def _fetch_previous_reading(self):
        """Get last reading for this connection."""
        last = frappe.db.sql("""
            SELECT current_reading FROM `tabWater Meter Reading`
            WHERE connection = %s AND name != %s
            ORDER BY reading_date DESC LIMIT 1
        """, [self.connection, self.name or ""])
        self.previous_reading = last[0][0] if last else 0

    def _calc_consumption(self):
        self.consumption = flt(self.current_reading) - flt(self.previous_reading)

    def _check_anomaly(self):
        """Flag anomalies automatically."""
        if self.consumption < 0:
            frappe.throw("القراءة الحالية أقل من السابقة")
        if self.consumption > 300:
            self.anomaly = 1
            frappe.msgprint("⚠️ تنبيه: استهلاك مرتفع جداً - يرجى المراجعة")


class WaterPayment(frappe.model.document.Document):

    def on_submit(self):
        """Update the linked bill's paid amount and status."""
        bill = frappe.get_doc("Water Billing", self.bill)
        bill.paid_amount     = flt(bill.paid_amount or 0) + flt(self.amount)
        bill.outstanding_amount = flt(bill.total_amount) - flt(bill.paid_amount)

        if flt(bill.outstanding_amount) <= 0:
            bill.status       = "Paid"
            bill.payment_date = today()
        elif flt(bill.paid_amount) > 0:
            bill.status = "Partially Paid"

        bill.payment_method = self.payment_method
        bill.save(ignore_permissions=True)
