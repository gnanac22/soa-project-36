import unittest
import os
import sqlite3
from orchestrator.doctor_service import init_db, DB_FILE

class TestDoctorServiceUnit(unittest.TestCase):

    def setUp(self):
        if os.path.exists(DB_FILE):
            os.remove(DB_FILE)
        init_db()

    def test_doctor_and_slot_lifecycle(self):
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # Insert doctor
        cursor.execute("""
        INSERT INTO doctors (name, specialization, department, facility_id, facility_name, email, phone, consultation_fee)
        VALUES ('Dr. Sarah Palmer', 'Cardiology', 'Cardiovascular', 'FAC-001', 'Central Hospital', 'sarah@medicare.com', '555-1234', 150.0)
        """)
        conn.commit()
        doc_id = cursor.lastrowid

        # Insert slot
        cursor.execute("""
        INSERT INTO time_slots (doctor_id, facility_id, facility_name, slot_date, start_time, end_time, status)
        VALUES (?, 'FAC-001', 'Central Hospital', '2026-11-05', '09:00', '09:30', 'AVAILABLE')
        """, (doc_id,))
        conn.commit()
        slot_id = cursor.lastrowid

        # Check availability
        cursor.execute("SELECT status FROM time_slots WHERE id = ?", (slot_id,))
        self.assertEqual(cursor.fetchone()[0], "AVAILABLE")

        # Book slot
        cursor.execute("UPDATE time_slots SET status = 'BOOKED', booked_appointment_id = 100 WHERE id = ?", (slot_id,))
        conn.commit()

        cursor.execute("SELECT status, booked_appointment_id FROM time_slots WHERE id = ?", (slot_id,))
        row = cursor.fetchone()
        self.assertEqual(row[0], "BOOKED")
        self.assertEqual(row[1], 100)

        # Release slot
        cursor.execute("UPDATE time_slots SET status = 'AVAILABLE', booked_appointment_id = NULL WHERE id = ?", (slot_id,))
        conn.commit()

        cursor.execute("SELECT status, booked_appointment_id FROM time_slots WHERE id = ?", (slot_id,))
        row = cursor.fetchone()
        self.assertEqual(row[0], "AVAILABLE")
        self.assertIsNone(row[1])

        conn.close()

if __name__ == "__main__":
    unittest.main()
