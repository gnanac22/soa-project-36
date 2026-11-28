import json
import sqlite3
import time
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from orchestrator.eureka_client import EurekaClient

DB_FILE = "/tmp/medicare_billing.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS consultation_invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        appointment_id INTEGER UNIQUE NOT NULL,
        patient_id INTEGER NOT NULL,
        patient_name TEXT NOT NULL,
        doctor_id INTEGER NOT NULL,
        doctor_name TEXT,
        facility_id TEXT,
        consultation_fee REAL NOT NULL,
        facility_charge REAL NOT NULL,
        discount_amount REAL DEFAULT 0.0,
        subtotal REAL NOT NULL,
        tax_rate REAL DEFAULT 0.05,
        tax_amount REAL NOT NULL,
        total_payable REAL NOT NULL,
        status TEXT DEFAULT 'UNPAID',
        payment_method TEXT,
        issued_at TEXT,
        paid_at TEXT
    )
    """)
    conn.commit()
    conn.close()

init_db()

class BillingHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status_code: int, data):
        response_bytes = json.dumps(data).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path.rstrip('/')
        query_params = urllib.parse.parse_qs(parsed_url.query)

        if path == "" or path == "/":
            from orchestrator.html_helper import get_service_landing_html
            content = get_service_landing_html(
                "Billing Service (Outpatient Consultation Billing)",
                8084,
                "Executes outpatient consultation billing calculation, applies doctor consultation fees, facility surcharges, 5% tax, and processes payments.",
                [
                    {"method": "GET", "path": "/billing/invoices", "desc": "List consultation invoices (filters: patientId, status)", "auth": "Bearer JWT"},
                    {"method": "POST", "path": "/billing/invoices", "desc": "Generate invoice (invoked by Appointment Service upon consultation)", "auth": "Bearer JWT"},
                    {"method": "GET", "path": "/billing/invoices/1", "desc": "Get specific consultation invoice details", "auth": "Bearer JWT"},
                    {"method": "GET", "path": "/billing/invoices/appointment/1", "desc": "Get invoice generated for appointment ID", "auth": "Bearer JWT"},
                    {"method": "POST", "path": "/billing/invoices/1/pay", "desc": "Settle invoice payment (CREDIT_CARD, INSURANCE, ONLINE)", "auth": "Bearer JWT"},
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
            self._send_json(200, {"status": "UP", "service": "billing-service"})
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        if path == "/billing/invoices":
            patient_id = query_params.get("patientId", [None])[0]
            status_filter = query_params.get("status", [None])[0]

            query = "SELECT id, appointment_id, patient_id, patient_name, doctor_id, doctor_name, facility_id, consultation_fee, facility_charge, discount_amount, subtotal, tax_rate, tax_amount, total_payable, status, payment_method, issued_at, paid_at FROM consultation_invoices WHERE 1=1"
            params = []
            if patient_id:
                query += " AND patient_id = ?"
                params.append(patient_id)
            if status_filter:
                query += " AND status = ?"
                params.append(status_filter)

            cursor.execute(query, params)
            rows = cursor.fetchall()
            invoices = []
            for r in rows:
                invoices.append({
                    "id": r[0], "appointmentId": r[1], "patientId": r[2], "patientName": r[3],
                    "doctorId": r[4], "doctorName": r[5], "facilityId": r[6],
                    "consultationFee": r[7], "facilityCharge": r[8], "discountAmount": r[9],
                    "subtotal": r[10], "taxRate": r[11], "taxAmount": r[12], "totalPayable": r[13],
                    "status": r[14], "paymentMethod": r[15], "issuedAt": r[16], "paidAt": r[17]
                })
            conn.close()
            self._send_json(200, invoices)

        elif path.startswith("/billing/invoices/appointment/"):
            parts = path.split('/')
            try:
                appt_id = int(parts[4])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid appointment ID"})
                return

            cursor.execute("""
            SELECT id, appointment_id, patient_id, patient_name, doctor_id, doctor_name, facility_id,
                   consultation_fee, facility_charge, discount_amount, subtotal, tax_rate, tax_amount,
                   total_payable, status, payment_method, issued_at, paid_at
            FROM consultation_invoices WHERE appointment_id = ?
            """, (appt_id,))
            row = cursor.fetchone()
            conn.close()
            if not row:
                self._send_json(404, {"error": "Invoice not found for appointment"})
                return

            self._send_json(200, {
                "id": row[0], "appointmentId": row[1], "patientId": row[2], "patientName": row[3],
                "doctorId": row[4], "doctorName": row[5], "facilityId": row[6],
                "consultationFee": row[7], "facilityCharge": row[8], "discountAmount": row[9],
                "subtotal": row[10], "taxRate": row[11], "taxAmount": row[12], "totalPayable": row[13],
                "currency": "INR", "currencySymbol": "₹",
                "status": row[14], "paymentMethod": row[15], "issuedAt": row[16], "paidAt": row[17]
            })

        elif path.startswith("/billing/invoices/"):
            parts = path.split('/')
            try:
                invoice_id = int(parts[3])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid invoice ID"})
                return

            cursor.execute("""
            SELECT id, appointment_id, patient_id, patient_name, doctor_id, doctor_name, facility_id,
                   consultation_fee, facility_charge, discount_amount, subtotal, tax_rate, tax_amount,
                   total_payable, status, payment_method, issued_at, paid_at
            FROM consultation_invoices WHERE id = ?
            """, (invoice_id,))
            row = cursor.fetchone()
            conn.close()
            if not row:
                self._send_json(404, {"error": "Invoice not found"})
                return

            self._send_json(200, {
                "id": row[0], "appointmentId": row[1], "patientId": row[2], "patientName": row[3],
                "doctorId": row[4], "doctorName": row[5], "facilityId": row[6],
                "consultationFee": row[7], "facilityCharge": row[8], "discountAmount": row[9],
                "subtotal": row[10], "taxRate": row[11], "taxAmount": row[12], "totalPayable": row[13],
                "currency": "INR", "currencySymbol": "₹",
                "status": row[14], "paymentMethod": row[15], "issuedAt": row[16], "paidAt": row[17]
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
            data = {}

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        if path == "/billing/invoices":
            appointment_id = data.get("appointmentId")
            patient_id = data.get("patientId")
            patient_name = data.get("patientName", "")
            doctor_id = data.get("doctorId")
            doctor_name = data.get("doctorName", "")
            facility_id = data.get("facilityId", "")

            # Check if invoice already exists
            cursor.execute("SELECT id, total_payable, status FROM consultation_invoices WHERE appointment_id = ?", (appointment_id,))
            existing = cursor.fetchone()
            if existing:
                conn.close()
                self._send_json(200, {"id": existing[0], "appointmentId": appointment_id, "totalPayable": existing[1], "status": existing[2]})
                return

            fee = float(data.get("consultationFee", 800.0))
            facility_charge = float(data.get("facilityCharge", 250.0))
            discount = float(data.get("discountAmount", 0.0))
            subtotal = max(0.0, fee + facility_charge - discount)
            tax_rate = 0.05
            tax_amount = round(subtotal * tax_rate, 2)
            total_payable = round(subtotal + tax_amount, 2)
            issued_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

            cursor.execute("""
            INSERT INTO consultation_invoices (
                appointment_id, patient_id, patient_name, doctor_id, doctor_name, facility_id,
                consultation_fee, facility_charge, discount_amount, subtotal, tax_rate, tax_amount,
                total_payable, status, issued_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'UNPAID', ?)
            """, (appointment_id, patient_id, patient_name, doctor_id, doctor_name, facility_id,
                  fee, facility_charge, discount, subtotal, tax_rate, tax_amount, total_payable, issued_at))
            conn.commit()
            inv_id = cursor.lastrowid
            conn.close()

            self._send_json(201, {
                "id": inv_id,
                "appointmentId": appointment_id,
                "patientId": patient_id,
                "patientName": patient_name,
                "doctorId": doctor_id,
                "doctorName": doctor_name,
                "facilityId": facility_id,
                "consultationFee": fee,
                "facilityCharge": facility_charge,
                "discountAmount": discount,
                "subtotal": subtotal,
                "taxRate": tax_rate,
                "taxAmount": tax_amount,
                "totalPayable": total_payable,
                "currency": "INR",
                "currencySymbol": "₹",
                "status": "UNPAID",
                "issuedAt": issued_at
            })

        elif path.startswith("/billing/invoices/") and path.endswith("/pay"):
            parts = path.split('/')
            try:
                inv_id = int(parts[3])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid invoice ID"})
                return

            cursor.execute("SELECT id, status FROM consultation_invoices WHERE id = ?", (inv_id,))
            inv = cursor.fetchone()
            if not inv:
                conn.close()
                self._send_json(404, {"error": "Invoice not found"})
                return

            payment_method = data.get("paymentMethod", "CREDIT_CARD")
            paid_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

            cursor.execute("UPDATE consultation_invoices SET status = 'PAID', payment_method = ?, paid_at = ? WHERE id = ?", (payment_method, paid_at, inv_id))
            conn.commit()
            conn.close()

            self._send_json(200, {
                "id": inv_id, "status": "PAID", "paymentMethod": payment_method, "paidAt": paid_at
            })
        else:
            conn.close()
            self._send_json(404, {"error": "Not Found"})

def create_billing_service(port: int = 8084, eureka_url: str = "http://127.0.0.1:8761"):
    server = HTTPServer(('127.0.0.1', port), BillingHandler)
    eureka_client = EurekaClient(eureka_url, "billing-service", port)
    return server, eureka_client

if __name__ == "__main__":
    server, client = create_billing_service(8084)
    client.start()
    print("Billing Service started on port 8084")
    try:
        server.serve_forever()
    finally:
        client.stop()
