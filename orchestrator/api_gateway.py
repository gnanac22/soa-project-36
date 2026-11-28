import json
import urllib.parse
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from orchestrator.jwt_util import verify_jwt
from orchestrator.eureka_client import EurekaClient

UNPROTECTED_PREFIXES = (
    "/auth/register",
    "/auth/login",
    "/auth/validate",
    "/health",
    "/actuator",
    "/eureka"
)

ROUTE_MAP = {
    "/auth": "AUTH-SERVICE",
    "/doctors": "DOCTOR-SERVICE",
    "/appointments": "APPOINTMENT-SERVICE",
    "/billing": "BILLING-SERVICE"
}

class GatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status_code: int, data):
        response_bytes = json.dumps(data).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()

    def _determine_target_service(self, path: str):
        for prefix, service_name in ROUTE_MAP.items():
            if path.startswith(prefix):
                return service_name
        return None

    def _handle_request(self, method: str):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        raw_query = parsed_url.query

        if path == "/" or path == "/index.html":
            import os
            html_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
            if os.path.exists(html_path):
                with open(html_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

        if path == "/health" or path == "/actuator/health":
            self._send_json(200, {"status": "UP", "service": "api-gateway"})
            return

        target_service = self._determine_target_service(path)
        if not target_service:
            self._send_json(404, {"error": f"No gateway route matched for path: {path}"})
            return

        # 1. JWT Authentication Check
        is_unprotected = any(path.startswith(prefix) for prefix in UNPROTECTED_PREFIXES)
        user_claims = {}
        if not is_unprotected:
            auth_header = self.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                self._send_json(401, {"error": "Missing or malformed Authorization Bearer header"})
                return

            token = auth_header[7:].strip()
            validation = verify_jwt(token)
            if not validation.get("valid"):
                self._send_json(401, {"error": "Invalid or expired JWT token", "details": validation.get("error")})
                return
            user_claims = validation

            # Role-Based Access Control (RBAC): Admin Privileges Guard
            role = user_claims.get("role", "").upper()
            # Only ADMIN can create or edit doctors
            if path == "/doctors" and method == "POST" and role != "ADMIN":
                self._send_json(403, {"error": "Access Denied: Only ADMIN is authorized to create doctor profiles."})
                return
            if path.startswith("/doctors/") and "/slots" not in path and method in ("PUT", "DELETE") and role != "ADMIN":
                self._send_json(403, {"error": "Access Denied: Only ADMIN is authorized to edit or delete physician profiles."})
                return
            # Only ADMIN or DOCTOR can allocate slots
            if "/slots" in path and method == "POST" and role not in ("ADMIN", "DOCTOR"):
                self._send_json(403, {"error": "Access Denied: Only ADMIN or DOCTOR is authorized to allocate consultation slots."})
                return

        # 2. Service Discovery & Load Balancing via Eureka
        eureka_client: EurekaClient = self.server.eureka_client
        instance = eureka_client.get_next_instance(target_service)
        if not instance:
            self._send_json(503, {"error": f"Service Unavailable: No healthy instances found for {target_service}"})
            return

        # 3. Proxy Request to Downstream Microservice
        target_url = f"http://{instance['host']}:{instance['port']}{path}"
        if raw_query:
            target_url += f"?{raw_query}"

        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else None

        req_headers = {"Content-Type": self.headers.get("Content-Type", "application/json")}
        if "Authorization" in self.headers:
            req_headers["Authorization"] = self.headers["Authorization"]

        # Forward authenticated user claims as downstream headers
        if user_claims:
            req_headers["X-User-Id"] = str(user_claims.get("userId", ""))
            req_headers["X-User-Name"] = str(user_claims.get("username", ""))
            req_headers["X-User-Role"] = str(user_claims.get("role", ""))

        try:
            req = urllib.request.Request(target_url, data=body, headers=req_headers, method=method)
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp_bytes = resp.read()
                self.send_response(resp.status)
                self.send_header('Content-Type', resp.headers.get('Content-Type', 'application/json'))
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('X-Forwarded-Service', target_service)
                self.send_header('X-Forwarded-Instance', instance.get('instanceId', ''))
                self.send_header('Content-Length', str(len(resp_bytes)))
                self.end_headers()
                self.wfile.write(resp_bytes)
        except urllib.error.HTTPError as he:
            err_body = he.read()
            self.send_response(he.code)
            self.send_header('Content-Type', he.headers.get('Content-Type', 'application/json'))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-Length', str(len(err_body)))
            self.end_headers()
            self.wfile.write(err_body)
        except Exception as e:
            # In-process fallback for sandboxed execution
            from orchestrator.transport import dispatch_http
            handler_map = {
                "AUTH-SERVICE": ("orchestrator.auth_service", "AuthHandler", None),
                "DOCTOR-SERVICE": ("orchestrator.doctor_service", "DoctorHandler", None),
                "BILLING-SERVICE": ("orchestrator.billing_service", "BillingHandler", None),
                "APPOINTMENT-SERVICE": ("orchestrator.appointment_service", "AppointmentHandler", getattr(self.server, "eureka_client", None)),
            }
            if target_service in handler_map:
                mod_name, cls_name, srv_cli = handler_map[target_service]
                import importlib
                mod = importlib.import_module(mod_name)
                h_cls = getattr(mod, cls_name)
                from orchestrator.transport import DummyServer
                d_srv = DummyServer(srv_cli) if srv_cli else DummyServer()
                body_json = json.loads(body.decode('utf-8')) if body else None
                full_path = f"{path}?{raw_query}" if raw_query else path
                status_code, resp_obj = dispatch_http(h_cls, method, full_path, headers=req_headers, body=body_json, server_obj=d_srv)
                self._send_json(status_code, resp_obj)
            else:
                self._send_json(502, {"error": f"Gateway Bad Gateway to {target_service}: {str(e)}"})

    def do_GET(self):
        self._handle_request("GET")

    def do_POST(self):
        self._handle_request("POST")

    def do_PUT(self):
        self._handle_request("PUT")

    def do_DELETE(self):
        self._handle_request("DELETE")

class GatewayServer(HTTPServer):
    def __init__(self, server_address, RequestHandlerClass, eureka_client):
        super().__init__(server_address, RequestHandlerClass)
        self.eureka_client = eureka_client

def create_api_gateway(port: int = 8080, eureka_url: str = "http://127.0.0.1:8761"):
    eureka_client = EurekaClient(eureka_url, "api-gateway", port)
    server = GatewayServer(('127.0.0.1', port), GatewayHandler, eureka_client)
    return server, eureka_client

if __name__ == "__main__":
    server, client = create_api_gateway(8080)
    client.start()
    print("API Gateway started on port 8080")
    try:
        server.serve_forever()
    finally:
        client.stop()
