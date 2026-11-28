import json
import sqlite3
import time
import urllib.parse
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from orchestrator.eureka_client import EurekaClient

DB_FILE = "/tmp/medicare_appointment.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        patient_name TEXT NOT NULL,
        patient_email TEXT NOT NULL,
        doctor_id INTEGER NOT NULL,
        doctor_name TEXT,
        facility_id TEXT,
        facility_name TEXT,
        slot_id INTEGER NOT NULL,
        appointment_date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        reason_for_visit TEXT,
        status TEXT DEFAULT 'CONFIRMED',
        invoice_id INTEGER,
        created_at TEXT,
        updated_at TEXT
    )
    """)
    conn.commit()
    conn.close()

init_db()

class AppointmentHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status_code: int, data):
        response_bytes = json.dumps(data).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def _call_service(self, service_name: str, path: str, method: str = "GET", data: dict = None):
        """Inter-service communication with Eureka service discovery and load balancing"""
        eureka_client: EurekaClient = self.server.eureka_client
        instance = eureka_client.get_next_instance(service_name)
        if not instance:
            raise RuntimeError(f"No available instances for service: {service_name}")

        url = f"http://{instance['host']}:{instance['port']}{path}"
        req_data = json.dumps(data).encode('utf-8') if data is not None else None
        headers = {"Content-Type": "application/json"}
        req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                content = resp.read().decode('utf-8')
                return json.loads(content) if content else {}
        except Exception:
            # In-process fallback for sandboxed environments
            from orchestrator.transport import dispatch_http
            if service_name == "DOCTOR-SERVICE":
                from orchestrator.doctor_service import DoctorHandler
                code, resp_data = dispatch_http(DoctorHandler, method, path, headers=headers, body=data)
            elif service_name == "BILLING-SERVICE":
                from orchestrator.billing_service import BillingHandler
                code, resp_data = dispatch_http(BillingHandler, method, path, headers=headers, body=data)
            else:
                raise RuntimeError(f"Unknown service: {service_name}")

            if code >= 400:
                raise RuntimeError(resp_data.get("error", f"HTTP {code}"))
            return resp_data

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path.rstrip('/')
        query_params = urllib.parse.parse_qs(parsed_url.query)

        if path == "" or path == "/":
            from orchestrator.html_helper import get_service_landing_html
            content = get_service_landing_html(
                "Appointment Service (Booking Lifecycle Orchestration)",
                8083,
                "Manages appointment booking lifecycles, eliminates scheduling conflicts, and coordinates inter-service calls with Doctor Service and Billing Service.",
                [
                    {"method": "GET", "path": "/appointments", "desc": "List appointments (filters: patientId, doctorId, status)", "auth": "Bearer JWT"},
                    {"method": "POST", "path": "/appointments", "desc": "Book appointment (verifies conflict & locks doctor slot)", "auth": "Bearer JWT"},
                    {"method": "GET", "path": "/appointments/1", "desc": "Get appointment details by ID", "auth": "Bearer JWT"},
                    {"method": "GET", "path": "/appointments/1/details", "desc": "Hydrated view aggregating Appointment + Doctor + Billing Invoice", "auth": "Bearer JWT"},
                    {"method": "PUT", "path": "/appointments/1/complete", "desc": "Complete appointment (triggers Billing Service consultation invoice)", "auth": "Bearer JWT"},
                    {"method": "PUT", "path": "/appointments/1/cancel", "desc": "Cancel appointment (invokes Doctor Service to release slot)", "auth": "Bearer JWT"},
                    {"method": "GET", "path": "/health", "desc": "Health check status endpoint", "auth": "Public"}
                ]
            )
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/health" or path == "/actuator/health":
            self._send_json(200, {"status": "UP", "service": "appointment-service"})
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        if path == "/appointments":
            patient_id = query_params.get("patientId", [None])[0]
            doctor_id = query_params.get("doctorId", [None])[0]
            status_filter = query_params.get("status", [None])[0]

            query = "SELECT id, patient_id, patient_name, patient_email, doctor_id, doctor_name, facility_id, facility_name, slot_id, appointment_date, start_time, end_time, reason_for_visit, status, invoice_id, created_at, updated_at FROM appointments WHERE 1=1"
            params = []
            if patient_id:
                query += " AND patient_id = ?"
                params.append(patient_id)
            if doctor_id:
                query += " AND doctor_id = ?"
                params.append(doctor_id)
            if status_filter:
                query += " AND status = ?"
                params.append(status_filter)

            cursor.execute(query, params)
            rows = cursor.fetchall()
            appts = []
            for r in rows:
                appts.append({
                    "id": r[0], "patientId": r[1], "patientName": r[2], "patientEmail": r[3],
                    "doctorId": r[4], "doctorName": r[5], "facilityId": r[6], "facilityName": r[7],
                    "slotId": r[8], "appointmentDate": r[9], "startTime": r[10], "endTime": r[11],
                    "reasonForVisit": r[12], "status": r[13], "invoiceId": r[14],
                    "createdAt": r[15], "updatedAt": r[16]
                })
            conn.close()
            self._send_json(200, appts)

        elif path.startswith("/appointments/") and path.endswith("/details"):
            parts = path.split('/')
            try:
                appt_id = int(parts[2])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid appointment ID"})
                return

            cursor.execute("SELECT id, patient_id, patient_name, patient_email, doctor_id, doctor_name, facility_id, facility_name, slot_id, appointment_date, start_time, end_time, reason_for_visit, status, invoice_id, created_at, updated_at FROM appointments WHERE id = ?", (appt_id,))
            row = cursor.fetchone()
            conn.close()
            if not row:
                self._send_json(404, {"error": "Appointment not found"})
                return

            appt_data = {
                "id": row[0], "patientId": row[1], "patientName": row[2], "patientEmail": row[3],
                "doctorId": row[4], "doctorName": row[5], "facilityId": row[6], "facilityName": row[7],
                "slotId": row[8], "appointmentDate": row[9], "startTime": row[10], "endTime": row[11],
                "reasonForVisit": row[12], "status": row[13], "invoiceId": row[14],
                "createdAt": row[15], "updatedAt": row[16]
            }

            # Hydrate Doctor details via Inter-Service communication
            doctor_data = None
            try:
                doctor_data = self._call_service("DOCTOR-SERVICE", f"/doctors/{row[4]}")
            except Exception:
                pass

            # Hydrate Invoice details via Inter-Service communication
            invoice_data = None
            if row[14]:
                try:
                    invoice_data = self._call_service("BILLING-SERVICE", f"/billing/invoices/{row[14]}")
                except Exception:
                    pass

            self._send_json(200, {
                "appointment": appt_data,
                "doctor": doctor_data,
                "invoice": invoice_data
            })

        elif path.startswith("/appointments/"):
            parts = path.split('/')
            try:
                appt_id = int(parts[2])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid appointment ID"})
                return

            cursor.execute("SELECT id, patient_id, patient_name, patient_email, doctor_id, doctor_name, facility_id, facility_name, slot_id, appointment_date, start_time, end_time, reason_for_visit, status, invoice_id, created_at, updated_at FROM appointments WHERE id = ?", (appt_id,))
            row = cursor.fetchone()
            conn.close()
            if not row:
                self._send_json(404, {"error": "Appointment not found"})
                return

            self._send_json(200, {
                "id": row[0], "patientId": row[1], "patientName": row[2], "patientEmail": row[3],
                "doctorId": row[4], "doctorName": row[5], "facilityId": row[6], "facilityName": row[7],
                "slotId": row[8], "appointmentDate": row[9], "startTime": row[10], "endTime": row[11],
                "reasonForVisit": row[12], "status": row[13], "invoiceId": row[14],
                "createdAt": row[15], "updatedAt": row[16]
            })
        else:
            conn.close()
            self._send_json(404, {"error": "Not Found"})

    def do_POST(self):
        path = self.path.split('?')[0].rstrip('/')
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else b'{}'
        try:
            data = json.loads(body.decode('utf-8'))
        except Exception:
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        if path == "/appointments":
            patient_id = data.get("patientId")
            patient_name = data.get("patientName", "Patient")
            patient_email = data.get("patientEmail", "")
            doctor_id = data.get("doctorId")
            slot_id = data.get("slotId")
            appointment_date = data.get("appointmentDate")
            start_time = data.get("startTime")
            end_time = data.get("endTime")
            reason = data.get("reasonForVisit", "General Consultation")

            if not patient_id or not doctor_id or not slot_id or not appointment_date or not start_time or not end_time:
                conn.close()
                self._send_json(400, {"error": "Missing required fields for appointment booking"})
                return

            # Conflict Elimination: Check if patient already has overlapping confirmed appointment
            cursor.execute("""
            SELECT id FROM appointments
            WHERE patient_id = ? AND appointment_date = ? AND status != 'CANCELLED'
              AND NOT (end_time <= ? OR start_time >= ?)
            """, (patient_id, appointment_date, start_time, end_time))
            if cursor.fetchone():
                conn.close()
                self._send_json(409, {"error": "Scheduling Conflict: Patient already has an appointment during this time window."})
                return

            # Inter-service call (Appointment -> Doctor): Fetch Doctor details
            try:
                doctor_info = self._call_service("DOCTOR-SERVICE", f"/doctors/{doctor_id}")
            except Exception as e:
                conn.close()
                self._send_json(400, {"error": f"Failed to retrieve doctor: {str(e)}"})
                return

            doc_name = doctor_info.get("name", "Doctor")
            fac_id = doctor_info.get("facilityId", "")
            fac_name = doctor_info.get("facilityName", "")

            # Create appointment
            now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            cursor.execute("""
            INSERT INTO appointments (
                patient_id, patient_name, patient_email, doctor_id, doctor_name, facility_id, facility_name,
                slot_id, appointment_date, start_time, end_time, reason_for_visit, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'CONFIRMED', ?, ?)
            """, (patient_id, patient_name, patient_email, doctor_id, doc_name, fac_id, fac_name,
                  slot_id, appointment_date, start_time, end_time, reason, now_iso, now_iso))
            conn.commit()
            appt_id = cursor.lastrowid

            # Inter-service call (Appointment -> Doctor): Lock slot atomically
            try:
                self._call_service("DOCTOR-SERVICE", f"/doctors/{doctor_id}/slots/{slot_id}/book", method="PUT", data={"appointmentId": appt_id})
            except Exception as e:
                # Rollback appointment if slot reservation failed
                cursor.execute("DELETE FROM appointments WHERE id = ?", (appt_id,))
                conn.commit()
                conn.close()
                self._send_json(409, {"error": f"Could not reserve time slot: {str(e)}"})
                return

            conn.close()
            self._send_json(201, {
                "id": appt_id, "patientId": patient_id, "patientName": patient_name,
                "patientEmail": patient_email, "doctorId": doctor_id, "doctorName": doc_name,
                "facilityId": fac_id, "facilityName": fac_name, "slotId": slot_id,
                "appointmentDate": appointment_date, "startTime": start_time, "endTime": end_time,
                "reasonForVisit": reason, "status": "CONFIRMED", "createdAt": now_iso
            })
        else:
            conn.close()
            self._send_json(404, {"error": "Not Found"})

    def do_PUT(self):
        path = self.path.split('?')[0].rstrip('/')
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # PUT /appointments/{id}/complete -> triggers Outpatient Consultation Billing
        if path.startswith("/appointments/") and path.endswith("/complete"):
            parts = path.split('/')
            try:
                appt_id = int(parts[2])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid appointment ID"})
                return

            cursor.execute("SELECT id, patient_id, patient_name, doctor_id, doctor_name, facility_id, status, invoice_id FROM appointments WHERE id = ?", (appt_id,))
            appt = cursor.fetchone()
            if not appt:
                conn.close()
                self._send_json(404, {"error": "Appointment not found"})
                return

            if appt[6] == "CANCELLED":
                conn.close()
                self._send_json(400, {"error": "Cannot complete a cancelled appointment"})
                return

            if appt[6] == "COMPLETED":
                conn.close()
                self._send_json(200, {"id": appt_id, "status": "COMPLETED", "invoiceId": appt[7]})
                return

            # Inter-service call (Appointment -> Doctor): Get Doctor consultation fee
            fee = 800.0
            try:
                doc = self._call_service("DOCTOR-SERVICE", f"/doctors/{appt[3]}")
                fee = float(doc.get("consultationFee", 800.0))
            except Exception:
                pass

            # Inter-service call (Appointment -> Billing): Generate Consultation Invoice
            invoice_id = None
            try:
                invoice_resp = self._call_service("BILLING-SERVICE", "/billing/invoices", method="POST", data={
                    "appointmentId": appt_id,
                    "patientId": appt[1],
                    "patientName": appt[2],
                    "doctorId": appt[3],
                    "doctorName": appt[4],
                    "facilityId": appt[5],
                    "consultationFee": fee,
                    "facilityCharge": 250.0,
                    "discountAmount": 0.0
                })
                invoice_id = invoice_resp.get("id")
            except Exception as e:
                conn.close()
                self._send_json(500, {"error": f"Failed to generate consultation billing invoice: {str(e)}"})
                return

            now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            cursor.execute("UPDATE appointments SET status = 'COMPLETED', invoice_id = ?, updated_at = ? WHERE id = ?", (invoice_id, now_iso, appt_id))
            conn.commit()
            conn.close()

            self._send_json(200, {
                "id": appt_id, "status": "COMPLETED", "invoiceId": invoice_id, "updatedAt": now_iso
            })

        # PUT /appointments/{id}/cancel -> releases doctor slot
        elif path.startswith("/appointments/") and path.endswith("/cancel"):
            parts = path.split('/')
            try:
                appt_id = int(parts[2])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid appointment ID"})
                return

            cursor.execute("SELECT id, doctor_id, slot_id, status FROM appointments WHERE id = ?", (appt_id,))
            appt = cursor.fetchone()
            if not appt:
                conn.close()
                self._send_json(404, {"error": "Appointment not found"})
                return

            if appt[3] == "COMPLETED":
                conn.close()
                self._send_json(400, {"error": "Cannot cancel an already completed appointment"})
                return

            # Inter-service call (Appointment -> Doctor): Release doctor slot
            try:
                self._call_service("DOCTOR-SERVICE", f"/doctors/{appt[1]}/slots/{appt[2]}/release", method="PUT")
            except Exception:
                pass

            now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            cursor.execute("UPDATE appointments SET status = 'CANCELLED', updated_at = ? WHERE id = ?", (now_iso, appt_id))
            conn.commit()
            conn.close()

            self._send_json(200, {"id": appt_id, "status": "CANCELLED", "updatedAt": now_iso})
        else:
            conn.close()
            self._send_json(404, {"error": "Not Found"})

class AppointmentServer(HTTPServer):
    def __init__(self, server_address, RequestHandlerClass, eureka_client):
        super().__init__(server_address, RequestHandlerClass)
        self.eureka_client = eureka_client

def create_appointment_service(port: int = 8083, eureka_url: str = "http://127.0.0.1:8761"):
    eureka_client = EurekaClient(eureka_url, "appointment-service", port)
    server = AppointmentServer(('127.0.0.1', port), AppointmentHandler, eureka_client)
    return server, eureka_client

if __name__ == "__main__":
    server, client = create_appointment_service(8083)
    client.start()
    print("Appointment Service started on port 8083")
    try:
        server.serve_forever()
    finally:
        client.stop()
