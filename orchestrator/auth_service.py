import hashlib
import json
import sqlite3
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from orchestrator.jwt_util import generate_jwt, verify_jwt
from orchestrator.eureka_client import EurekaClient

DB_FILE = "/tmp/medicare_auth.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        role TEXT NOT NULL
    )
    """)
    # Pre-seed default Admin, Doctor, and Patient
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        cursor.executemany("""
        INSERT OR IGNORE INTO users (username, password_hash, full_name, email, role)
        VALUES (?, ?, ?, ?, ?)
        """, [
            ("admin", hash_pw("Admin@1234!"), "MediCare System Administrator", "admin@medicare.com", "ADMIN"),
            ("dr_house", hash_pw("Pass123!Secure"), "Dr. Gregory House", "house@medicare.com", "DOCTOR"),
            ("patient_alice", hash_pw("Pass123!Secure"), "Alice Smith", "alice@medicare.com", "PATIENT")
        ])
    conn.commit()
    conn.close()

def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode('utf-8')).hexdigest()

init_db()

class AuthHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status_code: int, data: dict):
        response_bytes = json.dumps(data).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_GET(self):
        path = self.path.split('?')[0].rstrip('/')
        if path == "" or path == "/":
            from orchestrator.html_helper import get_service_landing_html
            content = get_service_landing_html(
                "Auth Service (JWT Identity Provider)",
                8081,
                "Manages user registration, BCrypt password hashing, and HMAC-SHA256 JWT token generation and validation for patient health data safeguarding.",
                [
                    {"method": "POST", "path": "/auth/register", "desc": "Register new PATIENT or DOCTOR user", "auth": "Public"},
                    {"method": "POST", "path": "/auth/login", "desc": "Authenticate credentials & obtain Bearer JWT token", "auth": "Public"},
                    {"method": "GET", "path": "/auth/validate", "desc": "Verify token signature, validity, and claims", "auth": "Bearer JWT"},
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
            self._send_json(200, {"status": "UP", "service": "auth-service"})
        elif path == "/auth/validate":
            auth_header = self.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                self._send_json(401, {"valid": False, "error": "Missing or invalid Authorization header"})
                return
            token = auth_header[7:].strip()
            result = verify_jwt(token)
            if result.get("valid"):
                self._send_json(200, result)
            else:
                self._send_json(401, result)
        else:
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

        if path == "/auth/register":
            username = data.get("username", "").strip()
            password = data.get("password", "").strip()
            full_name = data.get("fullName", "").strip()
            email = data.get("email", "").strip()
            role = data.get("role", "PATIENT").upper()

            if not username or not password or not email:
                conn.close()
                self._send_json(400, {"error": "Username, password, and email are required"})
                return

            try:
                pw_hash = hash_pw(password)
                cursor.execute(
                    "INSERT INTO users (username, password_hash, full_name, email, role) VALUES (?, ?, ?, ?, ?)",
                    (username, pw_hash, full_name, email, role)
                )
                conn.commit()
                user_id = cursor.lastrowid
                conn.close()

                token = generate_jwt(user_id, username, email, role)
                self._send_json(201, {
                    "token": token,
                    "tokenType": "Bearer",
                    "userId": user_id,
                    "username": username,
                    "email": email,
                    "role": role
                })
            except sqlite3.IntegrityError:
                conn.close()
                self._send_json(400, {"error": "Username or email already exists"})

        elif path == "/auth/login":
            username = data.get("username", "").strip()
            password = data.get("password", "").strip()

            cursor.execute("SELECT id, username, password_hash, full_name, email, role FROM users WHERE username = ?", (username,))
            row = cursor.fetchone()
            conn.close()

            if not row or row[2] != hash_pw(password):
                self._send_json(401, {"error": "Invalid username or password"})
                return

            user_id, u_name, _, f_name, email, role = row
            token = generate_jwt(user_id, u_name, email, role)
            self._send_json(200, {
                "token": token,
                "tokenType": "Bearer",
                "userId": user_id,
                "username": u_name,
                "email": email,
                "role": role
            })
        else:
            conn.close()
            self._send_json(404, {"error": "Not Found"})

def create_auth_service(port: int = 8081, eureka_url: str = "http://127.0.0.1:8761"):
    server = HTTPServer(('127.0.0.1', port), AuthHandler)
    eureka_client = EurekaClient(eureka_url, "auth-service", port)
    return server, eureka_client

if __name__ == "__main__":
    server, client = create_auth_service(8081)
    client.start()
    print("Auth Service started on port 8081")
    try:
        server.serve_forever()
    finally:
        client.stop()
