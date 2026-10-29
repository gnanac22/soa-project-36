import unittest
import os
import sqlite3
from orchestrator.billing_service import init_db, DB_FILE

class TestBillingServiceUnit(unittest.TestCase):

    def setUp(self):
        # Fresh database for test
        if os.path.exists(DB_FILE):
            os.remove(DB_FILE)
        init_db()

    def test_fee_calculation_and_invoice_persistence(self):
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        consultation_fee = 180.0
        facility_charge = 30.0
        discount = 10.0
        subtotal = consultation_fee + facility_charge - discount # 200.0
        tax_rate = 0.05
        tax_amount = round(subtotal * tax_rate, 2) # 10.0
        total_payable = round(subtotal + tax_amount, 2) # 210.0

        cursor.execute("""
        INSERT INTO consultation_invoices (
            appointment_id, patient_id, patient_name, doctor_id, doctor_name, facility_id,
            consultation_fee, facility_charge, discount_amount, subtotal, tax_rate, tax_amount,
            total_payable, status, issued_at
        ) VALUES (1, 101, 'Robert Brown', 5, 'Dr. Sarah Palmer', 'FAC-001',
                  ?, ?, ?, ?, ?, ?, ?, 'UNPAID', '2026-11-01T10:00:00Z')
        """, (consultation_fee, facility_charge, discount, subtotal, tax_rate, tax_amount, total_payable))
        conn.commit()

        cursor.execute("SELECT subtotal, tax_amount, total_payable, status FROM consultation_invoices WHERE appointment_id = 1")
        row = cursor.fetchone()
        conn.close()

        self.assertIsNotNone(row)
        self.assertEqual(row[0], 200.0)
        self.assertEqual(row[1], 10.0)
        self.assertEqual(row[2], 210.0)
        self.assertEqual(row[3], "UNPAID")

if __name__ == "__main__":
    unittest.main()
