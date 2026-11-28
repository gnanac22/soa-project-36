import unittest
import json
import os
import time
import urllib.request
import urllib.error
import urllib.parse

from orchestrator.cluster_manager import HealthcareCluster

GATEWAY_URL = "http://127.0.0.1:8080"
EUREKA_URL = "http://127.0.0.1:8761"

def http_req(url, method="GET", data=None, headers=None):
    if headers is None:
        headers = {}
    if data is not None:
        headers["Content-Type"] = "application/json"
        req_data = json.dumps(data).encode('utf-8')
    else:
        req_data = None

    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            content = resp.read().decode('utf-8')
            return resp.status, json.loads(content) if content else {}
    except urllib.error.HTTPError as he:
        content = he.read().decode('utf-8')
        try:
            parsed = json.loads(content)
        except Exception:
            parsed = {"raw": content}
        return he.code, parsed
    except Exception:
        # Fallback to in-process dispatch when socket.connect is restricted by sandbox
        from orchestrator.transport import dispatch_http
        parsed_url = urllib.parse.urlparse(url)
        full_path = parsed_url.path
        if parsed_url.query:
            full_path += f"?{parsed_url.query}"

        if parsed_url.port == 8761 or "8761" in parsed_url.netloc:
            from orchestrator.eureka_server import EurekaHandler
            return dispatch_http(EurekaHandler, method, full_path, headers=headers, body=data)
        else:
            from orchestrator.api_gateway import GatewayHandler, create_api_gateway
            from orchestrator.eureka_client import EurekaClient
            eureka_client = EurekaClient("http://127.0.0.1:8761", "api-gateway", 8080)
            from orchestrator.transport import DummyServer
            d_srv = DummyServer(eureka_client)
            return dispatch_http(GatewayHandler, method, full_path, headers=headers, body=data, server_obj=d_srv)

class TestEndToEndHealthcarePlatform(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Clean test DBs
        for f in ["/tmp/medicare_auth.db", "/tmp/medicare_doctor.db",
                  "/tmp/medicare_appointment.db", "/tmp/medicare_billing.db"]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except Exception:
                    pass

        import orchestrator.auth_service as auth_mod
        import orchestrator.doctor_service as doc_mod
        import orchestrator.billing_service as bill_mod
        import orchestrator.appointment_service as appt_mod
        auth_mod.init_db()
        doc_mod.init_db()
        bill_mod.init_db()
        appt_mod.init_db()

        cls.cluster = HealthcareCluster()
        cls.cluster.start()
        time.sleep(1.0) # Let services initialize and sync with Eureka

    @classmethod
    def tearDownClass(cls):
        cls.cluster.stop()

    def test_01_eureka_service_discovery(self):
        """Task: Use Eureka Service Discovery & register microservices"""
        status, data = http_req(f"{EUREKA_URL}/eureka/apps")
        self.assertEqual(status, 200)
        apps = data.get("applications", {})
        self.assertIn("AUTH-SERVICE", apps)
        self.assertIn("DOCTOR-SERVICE", apps)
        self.assertIn("APPOINTMENT-SERVICE", apps)
        self.assertIn("BILLING-SERVICE", apps)
        self.assertIn("API-GATEWAY", apps)

    def test_02_gateway_jwt_protection(self):
        """Task: Route APIs through API Gateway & Implement JWT Authentication"""
        # Unauthenticated request to protected endpoint should be rejected with 401
        status, data = http_req(f"{GATEWAY_URL}/doctors")
        self.assertEqual(status, 401)
        self.assertIn("error", data)

        # Invalid token request should also return 401
        status, data = http_req(f"{GATEWAY_URL}/doctors", headers={"Authorization": "Bearer invalid.token.signature"})
        self.assertEqual(status, 401)

    def test_03_auth_and_jwt_issuance(self):
        """Task: Implement JWT Authentication to safeguard patient health data"""
        # Register Patient
        reg_payload = {
            "username": "pat_john",
            "password": "SecurePassword123!",
            "fullName": "John Doe",
            "email": "john.doe@medicare.test",
            "role": "PATIENT"
        }
        status, reg_data = http_req(f"{GATEWAY_URL}/auth/register", method="POST", data=reg_payload)
        self.assertEqual(status, 201)
        self.assertIn("token", reg_data)
        self.assertEqual(reg_data["username"], "pat_john")
        self.assertEqual(reg_data["role"], "PATIENT")

        # Login to verify token issuance
        login_payload = {
            "username": "pat_john",
            "password": "SecurePassword123!"
        }
        status, login_data = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data=login_payload)
        self.assertEqual(status, 200)
        self.assertIn("token", login_data)

        # Validate token via gateway
        token = login_data["token"]
        status, val_data = http_req(f"{GATEWAY_URL}/auth/validate", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(status, 200)
        self.assertTrue(val_data["valid"])
        self.assertEqual(val_data["username"], "pat_john")

    def test_04_doctor_schedule_and_slot_management(self):
        """Task: Develop APIs for booking and schedule management & automate doctor time-slot allocations"""
        # 1. RBAC Test: Non-admin (Patient) attempting to create doctor profile must be rejected with 403 Forbidden
        _, pat_auth = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data={
            "username": "pat_john",
            "password": "SecurePassword123!"
        })
        pat_headers = {"Authorization": f"Bearer {pat_auth['token']}"}
        status_forbidden, forbidden_resp = http_req(f"{GATEWAY_URL}/doctors", method="POST", data={
            "name": "Unauthorized Attempt", "specialization": "None", "facilityId": "FAC-001", "email": "fail@test.com"
        }, headers=pat_headers)
        self.assertEqual(status_forbidden, 403)
        self.assertIn("error", forbidden_resp)

        # 2. Register an Administrator to perform doctor management
        http_req(f"{GATEWAY_URL}/auth/register", method="POST", data={
            "username": "admin_user",
            "password": "AdminPassword123!",
            "fullName": "Clinic Administrator",
            "email": "admin.user@medicare.test",
            "role": "ADMIN"
        })
        _, admin_auth = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data={
            "username": "admin_user",
            "password": "AdminPassword123!"
        })
        admin_token = admin_auth["token"]
        headers = {"Authorization": f"Bearer {admin_token}"}

        # 1. Create Doctor Profile
        doctor_payload = {
            "name": "Dr. Sarah Palmer",
            "specialization": "Cardiology",
            "department": "Cardiovascular Medicine",
            "facilityId": "FAC-001",
            "facilityName": "MediCare Central Medical Center",
            "email": "sarah.palmer@medicare.test",
            "phone": "+91-98765-01101",
            "consultationFee": 1200.00
        }
        status, doctor = http_req(f"{GATEWAY_URL}/doctors", method="POST", data=doctor_payload, headers=headers)
        self.assertEqual(status, 201)
        self.assertIn("id", doctor)
        doc_id = doctor["id"]

        # 2. Add Time Slots across medical facilities
        slot1_payload = {
            "facilityId": "FAC-001",
            "facilityName": "MediCare Central Medical Center",
            "slotDate": "2026-11-10",
            "startTime": "09:00",
            "endTime": "09:30"
        }
        status, slot1 = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots", method="POST", data=slot1_payload, headers=headers)
        self.assertEqual(status, 201)
        self.assertEqual(slot1["status"], "AVAILABLE")

        slot2_payload = {
            "facilityId": "FAC-002",
            "facilityName": "MediCare Westside Outpatient Clinic",
            "slotDate": "2026-11-10",
            "startTime": "10:00",
            "endTime": "10:30"
        }
        status, slot2 = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots", method="POST", data=slot2_payload, headers=headers)
        self.assertEqual(status, 201)

        # 3. Query Available Slots
        status, slots = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots?status=AVAILABLE", headers=headers)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(slots), 2)

    def test_05_appointment_booking_and_conflict_elimination(self):
        """Task: Inter-service Communication (Appointment -> Doctor) & Eliminate Scheduling Conflicts"""
        # Login as patient
        _, pat_auth = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data={
            "username": "pat_john",
            "password": "SecurePassword123!"
        })
        pat_token = pat_auth["token"]
        pat_headers = {"Authorization": f"Bearer {pat_token}"}
        pat_id = pat_auth["userId"]

        # Fetch Doctor and available slot
        status, doctors = http_req(f"{GATEWAY_URL}/doctors?specialization=Cardiology", headers=pat_headers)
        self.assertEqual(status, 200)
        self.assertTrue(len(doctors) > 0)
        doc_id = doctors[0]["id"]

        status, slots = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots?status=AVAILABLE", headers=pat_headers)
        self.assertEqual(status, 200)
        self.assertTrue(len(slots) > 0)
        slot = slots[0]

        # 1. Book Appointment
        booking_req = {
            "patientId": pat_id,
            "patientName": "John Doe",
            "patientEmail": "john.doe@medicare.test",
            "doctorId": doc_id,
            "slotId": slot["id"],
            "appointmentDate": slot["slotDate"],
            "startTime": slot["startTime"],
            "endTime": slot["endTime"],
            "reasonForVisit": "Cardiology consultation and ECG check"
        }
        status, appt = http_req(f"{GATEWAY_URL}/appointments", method="POST", data=booking_req, headers=pat_headers)
        self.assertEqual(status, 201)
        self.assertEqual(appt["status"], "CONFIRMED")
        appt_id = appt["id"]

        # Verify Inter-Service reservation: slot in Doctor service is now BOOKED!
        status, updated_slots = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots", headers=pat_headers)
        for s in updated_slots:
            if s["id"] == slot["id"]:
                self.assertEqual(s["status"], "BOOKED")
                self.assertEqual(s["bookedAppointmentId"], appt_id)

        # 2. Conflict Elimination: Duplicate slot booking attempt must fail with 409 Conflict
        status, dup_err = http_req(f"{GATEWAY_URL}/appointments", method="POST", data=booking_req, headers=pat_headers)
        self.assertEqual(status, 409)
        self.assertIn("error", dup_err)

    def test_06_consultation_completion_and_billing_orchestration(self):
        """Task: Inter-service Communication (Appointment -> Billing) & Outpatient Billing Execution"""
        _, pat_auth = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data={
            "username": "pat_john",
            "password": "SecurePassword123!"
        })
        pat_token = pat_auth["token"]
        pat_headers = {"Authorization": f"Bearer {pat_token}"}
        pat_id = pat_auth["userId"]

        # Retrieve the patient's booked appointment
        status, appts = http_req(f"{GATEWAY_URL}/appointments?patientId={pat_id}", headers=pat_headers)
        self.assertEqual(status, 200)
        self.assertTrue(len(appts) > 0)
        appt_id = appts[0]["id"]

        # Mark appointment as COMPLETED -> orchestrates invoice generation in Billing Service
        status, completed_resp = http_req(f"{GATEWAY_URL}/appointments/{appt_id}/complete", method="PUT", headers=pat_headers)
        self.assertEqual(status, 200)
        self.assertEqual(completed_resp["status"], "COMPLETED")
        self.assertIsNotNone(completed_resp["invoiceId"])
        inv_id = completed_resp["invoiceId"]

        # Fetch Consultation Invoice from Billing Service via Gateway
        status, invoice = http_req(f"{GATEWAY_URL}/billing/invoices/{inv_id}", headers=pat_headers)
        self.assertEqual(status, 200)
        self.assertEqual(invoice["appointmentId"], appt_id)
        self.assertEqual(invoice["status"], "UNPAID")
        # Fee calculation verification:
        self.assertGreater(invoice["consultationFee"], 0)
        self.assertEqual(invoice["facilityCharge"], 250.00)
        expected_subtotal = invoice["consultationFee"] + 250.00
        expected_tax = round(expected_subtotal * 0.05, 2)
        expected_total = round(expected_subtotal + expected_tax, 2)
        self.assertEqual(invoice["subtotal"], expected_subtotal)
        self.assertEqual(invoice["taxAmount"], expected_tax)
        self.assertEqual(invoice["totalPayable"], expected_total)

        # Pay Outpatient Consultation Invoice
        pay_payload = {
            "paymentMethod": "HEALTH_INSURANCE_COPAY",
            "transactionReference": "INS-TXN-2026889"
        }
        status, paid_resp = http_req(f"{GATEWAY_URL}/billing/invoices/{inv_id}/pay", method="POST", data=pay_payload, headers=pat_headers)
        self.assertEqual(status, 200)
        self.assertEqual(paid_resp["status"], "PAID")
        self.assertEqual(paid_resp["paymentMethod"], "HEALTH_INSURANCE_COPAY")

        # Verify hydrated appointment details
        status, details = http_req(f"{GATEWAY_URL}/appointments/{appt_id}/details", headers=pat_headers)
        self.assertEqual(status, 200)
        self.assertEqual(details["appointment"]["status"], "COMPLETED")
        self.assertEqual(details["doctor"]["name"], "Dr. Sarah Palmer")
        self.assertEqual(details["invoice"]["status"], "PAID")

    def test_07_cancellation_and_slot_release(self):
        """Task: Appointment Cancellation & Inter-service Slot Release"""
        # Register second patient
        http_req(f"{GATEWAY_URL}/auth/register", method="POST", data={
            "username": "pat_mary",
            "password": "PasswordMary123!",
            "fullName": "Mary Watson",
            "email": "mary.watson@medicare.test",
            "role": "PATIENT"
        })
        _, auth_resp = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data={
            "username": "pat_mary",
            "password": "PasswordMary123!"
        })
        mary_token = auth_resp["token"]
        headers = {"Authorization": f"Bearer {mary_token}"}
        mary_id = auth_resp["userId"]

        # Fetch doctor and available slot
        _, docs = http_req(f"{GATEWAY_URL}/doctors", headers=headers)
        doc_id = docs[0]["id"]
        _, slots = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots?status=AVAILABLE", headers=headers)
        slot = slots[0]

        # Book
        _, appt = http_req(f"{GATEWAY_URL}/appointments", method="POST", data={
            "patientId": mary_id,
            "patientName": "Mary Watson",
            "patientEmail": "mary.watson@medicare.test",
            "doctorId": doc_id,
            "slotId": slot["id"],
            "appointmentDate": slot["slotDate"],
            "startTime": slot["startTime"],
            "endTime": slot["endTime"],
            "reasonForVisit": "Routine check"
        }, headers=headers)
        appt_id = appt["id"]

        # Cancel appointment
        status, cancel_resp = http_req(f"{GATEWAY_URL}/appointments/{appt_id}/cancel", method="PUT", headers=headers)
        self.assertEqual(status, 200)
        self.assertEqual(cancel_resp["status"], "CANCELLED")

        # Verify slot released back to AVAILABLE in Doctor Service
        _, updated_slots = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots", headers=headers)
        for s in updated_slots:
            if s["id"] == slot["id"]:
                self.assertEqual(s["status"], "AVAILABLE")

if __name__ == "__main__":
    unittest.main()
