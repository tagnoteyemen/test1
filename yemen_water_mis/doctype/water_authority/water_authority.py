
import frappe
from frappe.model.document import Document

class WaterAuthority(Document):
	def validate(self):
		# Ensure authority name is properly formatted
		if self.authority_name:
			self.authority_name = self.authority_name.strip()
		
		# Log info for PMU Aden
		if self.hq_city == "Aden":
			frappe.msgprint("تنبيه: أنت تقوم بتعديل بيانات المؤسسة الرئيسية في عدن")
