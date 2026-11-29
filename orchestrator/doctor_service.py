import json
import sqlite3
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from orchestrator.eureka_client import EurekaClient

DB_FILE = "/tmp/medicare_doctor.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        specialization TEXT NOT NULL,
        department TEXT NOT NULL,
        facility_id TEXT NOT NULL,
        facility_name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT,
        consultation_fee REAL NOT NULL,
        status TEXT DEFAULT 'ACTIVE'
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS time_slots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doctor_id INTEGER NOT NULL,
        facility_id TEXT NOT NULL,
        facility_name TEXT,
        slot_date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        status TEXT DEFAULT 'AVAILABLE',
        booked_appointment_id INTEGER,
        FOREIGN KEY (doctor_id) REFERENCES doctors(id)
    )
    """)
    cursor.execute("""
    DELETE FROM time_slots
    WHERE doctor_id IN (
        SELECT id FROM doctors WHERE name = 'Dr. James Wilson'
    )
    """)
    cursor.execute("DELETE FROM doctors WHERE name = 'Dr. James Wilson'")
    cursor.execute("SELECT COUNT(*) FROM doctors")
    if cursor.fetchone()[0] == 0:
        cursor.executemany("""
        INSERT INTO doctors (name, specialization, department, facility_id, facility_name, email, phone, consultation_fee, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
        """, [
            ("Dr. Sarah Palmer", "Cardiology", "Cardiovascular Medicine", "FAC-001", "MediCare Central Hospital", "sarah.palmer@medicare.com", "+91-98765-01101", 1200.00),
            ("Dr. Gregory House", "General Medicine", "Diagnostic Medicine", "FAC-002", "MediCare Westside Clinic", "gregory.house@medicare.com", "+91-98765-01102", 1500.00),
            ("Dr. John Watson", "General Medicine", "Internal Medicine", "FAC-CENTRAL", "MediCare Central Hospital", "dr.watson@medicare.com", "+1-800-Watson-MD", 800.00)
        ])
        # Also seed availability slots for tomorrow
        import datetime
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        cursor.executemany("""
        INSERT INTO time_slots (doctor_id, facility_id, facility_name, slot_date, start_time, end_time, status)
        VALUES (?, ?, ?, ?, ?, ?, 'AVAILABLE')
        """, [
            (1, "FAC-001", "MediCare Central Hospital", tomorrow, "09:00", "09:30"),
            (1, "FAC-001", "MediCare Central Hospital", tomorrow, "10:00", "10:30"),
            (2, "FAC-002", "MediCare Westside Clinic", tomorrow, "11:00", "11:30"),
            (3, "FAC-CENTRAL", "MediCare Central Hospital", tomorrow, "15:00", "15:30")
        ])
    conn.commit()
    conn.close()

init_db()

class DoctorHandler(BaseHTTPRequestHandler):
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
                "Doctor Service (Physician Profiles & Schedules)",
                8082,
                "Coordinates doctor availability schedules, physician profile management, and multi-facility consultation time-slot allocations.",
                [
                    {"method": "GET", "path": "/doctors", "desc": "List registered physicians (filters: specialization, facilityId)", "auth": "Bearer JWT"},
                    {"method": "POST", "path": "/doctors", "desc": "Register new doctor profile with consultation fee", "auth": "Bearer JWT"},
                    {"method": "GET", "path": "/doctors/1", "desc": "Get specific physician profile details", "auth": "Bearer JWT"},
                    {"method": "POST", "path": "/doctors/1/slots", "desc": "Allocate availability time slots across facilities", "auth": "Bearer JWT"},
                    {"method": "GET", "path": "/doctors/1/slots", "desc": "Query doctor availability time slots", "auth": "Bearer JWT"},
                    {"method": "PUT", "path": "/doctors/1/slots/1/book", "desc": "Atomically reserve time slot (called by Appointment Service)", "auth": "Bearer JWT"},
                    {"method": "PUT", "path": "/doctors/1/slots/1/release", "desc": "Release time slot back to available pool on cancellation", "auth": "Bearer JWT"},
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
            self._send_json(200, {"status": "UP", "service": "doctor-service"})
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        if path == "/doctors":
            specialization = query_params.get("specialization", [None])[0]
            facility_id = query_params.get("facilityId", [None])[0]

            query = "SELECT id, name, specialization, department, facility_id, facility_name, email, phone, consultation_fee, status FROM doctors WHERE 1=1"
            params = []
            if specialization:
                query += " AND LOWER(specialization) = LOWER(?)"
                params.append(specialization)
            if facility_id:
                query += " AND facility_id = ?"
                params.append(facility_id)

            cursor.execute(query, params)
            rows = cursor.fetchall()
            doctors = []
            for r in rows:
                doctors.append({
                    "id": r[0], "name": r[1], "specialization": r[2], "department": r[3],
                    "facilityId": r[4], "facilityName": r[5], "email": r[6], "phone": r[7],
                    "consultationFee": r[8], "status": r[9]
                })
            conn.close()
            self._send_json(200, doctors)

        elif path.startswith("/doctors/") and path.endswith("/slots"):
            # GET /doctors/{id}/slots
            parts = path.split('/')
            try:
                doctor_id = int(parts[2])
            except ValueError:
                conn.close()
                self._send_json(400, {"error": "Invalid doctor ID"})
                return

            date_filter = query_params.get("date", [None])[0]
            status_filter = query_params.get("status", [None])[0]

            query = "SELECT id, doctor_id, facility_id, facility_name, slot_date, start_time, end_time, status, booked_appointment_id FROM time_slots WHERE doctor_id = ?"
            params = [doctor_id]
            if date_filter:
                query += " AND slot_date = ?"
                params.append(date_filter)
            if status_filter:
                query += " AND status = ?"
                params.append(status_filter)

            cursor.execute(query, params)
            rows = cursor.fetchall()
            slots = []
            for r in rows:
                slots.append({
                    "id": r[0], "doctorId": r[1], "facilityId": r[2], "facilityName": r[3],
                    "slotDate": r[4], "startTime": r[5], "endTime": r[6],
                    "status": r[7], "bookedAppointmentId": r[8]
                })
            conn.close()
            self._send_json(200, slots)

        elif path.startswith("/doctors/"):
            # GET /doctors/{id}
            parts = path.split('/')
            try:
                doctor_id = int(parts[2])
            except ValueError:
                conn.close()
                self._send_json(400, {"error": "Invalid doctor ID"})
                return

            cursor.execute("SELECT id, name, specialization, department, facility_id, facility_name, email, phone, consultation_fee, status FROM doctors WHERE id = ?", (doctor_id,))
            row = cursor.fetchone()
            conn.close()
            if not row:
                self._send_json(404, {"error": "Doctor not found"})
                return

            self._send_json(200, {
                "id": row[0], "name": row[1], "specialization": row[2], "department": row[3],
                "facilityId": row[4], "facilityName": row[5], "email": row[6], "phone": row[7],
                "consultationFee": row[8], "status": row[9]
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

        if path == "/doctors":
            name = data.get("name")
            specialization = data.get("specialization")
            department = data.get("department", "General")
            facility_id = data.get("facilityId")
            facility_name = data.get("facilityName", "General Facility")
            email = data.get("email")
            phone = data.get("phone", "")
            consultation_fee = float(data.get("consultationFee", 100.0))

            if not name or not specialization or not facility_id or not email:
                conn.close()
                self._send_json(400, {"error": "Missing required fields for doctor"})
                return

            cursor.execute("""
            INSERT INTO doctors (name, specialization, department, facility_id, facility_name, email, phone, consultation_fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (name, specialization, department, facility_id, facility_name, email, phone, consultation_fee))
            conn.commit()
            doc_id = cursor.lastrowid
            conn.close()

            self._send_json(201, {
                "id": doc_id, "name": name, "specialization": specialization,
                "department": department, "facilityId": facility_id, "facilityName": facility_name,
                "email": email, "phone": phone, "consultationFee": consultation_fee, "status": "ACTIVE"
            })

        elif path.startswith("/doctors/") and path.endswith("/slots"):
            parts = path.split('/')
            try:
                doctor_id = int(parts[2])
            except ValueError:
                conn.close()
                self._send_json(400, {"error": "Invalid doctor ID"})
                return

            cursor.execute("SELECT facility_id, facility_name FROM doctors WHERE id = ?", (doctor_id,))
            doc_row = cursor.fetchone()
            if not doc_row:
                conn.close()
                self._send_json(404, {"error": "Doctor not found"})
                return

            facility_id = data.get("facilityId") or doc_row[0]
            facility_name = data.get("facilityName") or doc_row[1]
            slot_date = data.get("slotDate")
            start_time = data.get("startTime")
            end_time = data.get("endTime")

            if not slot_date or not start_time or not end_time:
                conn.close()
                self._send_json(400, {"error": "slotDate, startTime, and endTime are required"})
                return

            cursor.execute("""
            INSERT INTO time_slots (doctor_id, facility_id, facility_name, slot_date, start_time, end_time, status)
            VALUES (?, ?, ?, ?, ?, ?, 'AVAILABLE')
            """, (doctor_id, facility_id, facility_name, slot_date, start_time, end_time))
            conn.commit()
            slot_id = cursor.lastrowid
            conn.close()

            self._send_json(201, {
                "id": slot_id, "doctorId": doctor_id, "facilityId": facility_id,
                "facilityName": facility_name, "slotDate": slot_date,
                "startTime": start_time, "endTime": end_time, "status": "AVAILABLE"
            })
        else:
            conn.close()
            self._send_json(404, {"error": "Not Found"})

    def do_PUT(self):
        path = self.path.split('?')[0].rstrip('/')
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else b'{}'
        try:
            data = json.loads(body.decode('utf-8'))
        except Exception:
            data = {}

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # PUT /doctors/{id}/slots/{slotId}/book
        if "/slots/" in path and path.endswith("/book"):
            parts = path.split('/')
            try:
                doctor_id = int(parts[2])
                slot_id = int(parts[4])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid URL path"})
                return

            appointment_id = data.get("appointmentId")
            cursor.execute("SELECT id, status FROM time_slots WHERE id = ? AND doctor_id = ?", (slot_id, doctor_id))
            slot = cursor.fetchone()
            if not slot:
                conn.close()
                self._send_json(404, {"error": "Slot not found"})
                return

            if slot[1] != "AVAILABLE":
                conn.close()
                self._send_json(409, {"error": f"Slot is already {slot[1]}"})
                return

            cursor.execute("UPDATE time_slots SET status = 'BOOKED', booked_appointment_id = ? WHERE id = ?", (appointment_id, slot_id))
            conn.commit()
            conn.close()

            self._send_json(200, {
                "id": slot_id, "doctorId": doctor_id, "status": "BOOKED", "bookedAppointmentId": appointment_id
            })

        # PUT /doctors/{id}/slots/{slotId}/release
        elif "/slots/" in path and path.endswith("/release"):
            parts = path.split('/')
            try:
                doctor_id = int(parts[2])
                slot_id = int(parts[4])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid URL path"})
                return

            cursor.execute("UPDATE time_slots SET status = 'AVAILABLE', booked_appointment_id = NULL WHERE id = ? AND doctor_id = ?", (slot_id, doctor_id))
            conn.commit()
            conn.close()
            self._send_json(200, {"id": slot_id, "doctorId": doctor_id, "status": "AVAILABLE"})

        # PUT /doctors/{id}
        elif path.startswith("/doctors/"):
            parts = path.split('/')
            try:
                doctor_id = int(parts[2])
            except (ValueError, IndexError):
                conn.close()
                self._send_json(400, {"error": "Invalid doctor ID"})
                return

            fields = []
            vals = []
            for k, col in [("name", "name"), ("specialization", "specialization"), ("department", "department"),
                           ("facilityId", "facility_id"), ("facilityName", "facility_name"),
                           ("email", "email"), ("phone", "phone"), ("consultationFee", "consultation_fee"), ("status", "status")]:
                if k in data:
                    fields.append(f"{col} = ?")
                    vals.append(data[k])

            if fields:
                vals.append(doctor_id)
                cursor.execute(f"UPDATE doctors SET {', '.join(fields)} WHERE id = ?", vals)
                conn.commit()

            cursor.execute("SELECT id, name, specialization, department, facility_id, facility_name, email, phone, consultation_fee, status FROM doctors WHERE id = ?", (doctor_id,))
            row = cursor.fetchone()
            conn.close()
            if not row:
                self._send_json(404, {"error": "Doctor not found"})
                return

            self._send_json(200, {
                "id": row[0], "name": row[1], "specialization": row[2], "department": row[3],
                "facilityId": row[4], "facilityName": row[5], "email": row[6], "phone": row[7],
                "consultationFee": row[8], "status": row[9]
            })
        else:
            conn.close()
            self._send_json(404, {"error": "Not Found"})

def create_doctor_service(port: int = 8082, eureka_url: str = "http://127.0.0.1:8761"):
    server = HTTPServer(('127.0.0.1', port), DoctorHandler)
    eureka_client = EurekaClient(eureka_url, "doctor-service", port)
    return server, eureka_client

if __name__ == "__main__":
    server, client = create_doctor_service(8082)
    client.start()
    print("Doctor Service started on port 8082")
    try:
        server.serve_forever()
    finally:
        client.stop()
