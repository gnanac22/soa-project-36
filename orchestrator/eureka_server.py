import json
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

class EurekaRegistry:
    def __init__(self):
        self.lock = threading.Lock()
        # Structure: { app_name: { instance_id: { "instanceId": ..., "host": ..., "port": ..., "status": "UP", "lastHeartbeat": timestamp } } }
        self.apps = {}

    def register(self, app_name: str, instance_data: dict):
        app_name = app_name.upper()
        instance_id = instance_data.get("instanceId", f"{app_name}:{instance_data.get('port')}")
        instance_data["instanceId"] = instance_id
        instance_data["lastHeartbeat"] = time.time()
        instance_data["status"] = instance_data.get("status", "UP")

        with self.lock:
            if app_name not in self.apps:
                self.apps[app_name] = {}
            self.apps[app_name][instance_id] = instance_data
        return instance_data

    def renew_heartbeat(self, app_name: str, instance_id: str) -> bool:
        app_name = app_name.upper()
        with self.lock:
            if app_name in self.apps and instance_id in self.apps[app_name]:
                self.apps[app_name][instance_id]["lastHeartbeat"] = time.time()
                self.apps[app_name][instance_id]["status"] = "UP"
                return True
        return False

    def deregister(self, app_name: str, instance_id: str) -> bool:
        app_name = app_name.upper()
        with self.lock:
            if app_name in self.apps and instance_id in self.apps[app_name]:
                del self.apps[app_name][instance_id]
                return True
        return False

    def get_app_instances(self, app_name: str):
        app_name = app_name.upper()
        now = time.time()
        with self.lock:
            instances = []
            if app_name in self.apps:
                for inst_id, inst in self.apps[app_name].items():
                    # Evict if inactive for over 90 seconds
                    if now - inst.get("lastHeartbeat", 0) < 90:
                        instances.append(inst)
            return instances

    def get_all_apps(self):
        now = time.time()
        with self.lock:
            result = {}
            for app_name, inst_map in self.apps.items():
                active_instances = [inst for inst in inst_map.values() if now - inst.get("lastHeartbeat", 0) < 90]
                if active_instances:
                    result[app_name] = active_instances
            return result

registry = EurekaRegistry()

class EurekaHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass # Suppress noisy server logs

    def _send_json(self, status_code: int, data: dict):
        response_bytes = json.dumps(data).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_GET(self):
        path = self.path.split('?')[0].rstrip('/')

        if path == "" or path == "/" or path == "/dashboard":
            apps = registry.get_all_apps()
            rows_html = ""
            for app, insts in apps.items():
                for inst in insts:
                    port = inst.get('port')
                    url = f"http://localhost:{port}/"
                    rows_html += f"<tr><td><span style='background:#dcfce7;color:#166534;padding:4px 10px;border-radius:12px;font-weight:bold;'>{inst.get('status','UP')}</span></td><td><strong>{app}</strong></td><td><code>{inst.get('instanceId')}</code></td><td><a href='{url}' target='_blank' style='color:#0284c7;font-weight:600;text-decoration:none;'>{url} &rarr;</a></td><td><strong>{port}</strong></td></tr>"
            
            if not rows_html:
                rows_html = "<tr><td colspan='5' style='text-align:center;color:#64748b;'>No applications currently registered.</td></tr>"

            html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Eureka Discovery Dashboard - MediCare</title>
    <style>
        body {{ font-family: -apple-system, sans-serif; background: #f8fafc; color: #0f172a; padding: 30px; }}
        .header {{ background: #1e293b; color: white; padding: 20px 24px; border-radius: 8px; margin-bottom: 24px; display: flex; justify-content: space-between; align-items: center; }}
        table {{ width: 100%; border-collapse: collapse; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
        th, td {{ padding: 12px 16px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 14px; }}
        th {{ background: #f1f5f9; color: #475569; }}
    </style>
</head>
<body>
    <div class="header">
        <h2>🌐 Spring Cloud Netflix Eureka Service Registry</h2>
        <span>MediCare Health Alliances Platform</span>
    </div>
    <table>
        <thead>
            <tr><th>Status</th><th>Application Name</th><th>Instance ID</th><th>Service URL</th><th>Port</th></tr>
        </thead>
        <tbody>
            {rows_html}
        </tbody>
    </table>
    <p style="margin-top: 20px; font-size: 13px; color: #64748b;">JSON Registry Endpoint: <a href="/eureka/apps" style="color: #0284c7;">/eureka/apps</a></p>
</body>
</html>"""
            html_bytes = html.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(html_bytes)))
            self.end_headers()
            self.wfile.write(html_bytes)
            return

        if path == "/eureka/apps" or path == "/eureka":
            self._send_json(200, {"applications": registry.get_all_apps()})
        elif path.startswith("/eureka/apps/"):
            parts = path.split('/')
            app_name = parts[3].upper()
            instances = registry.get_app_instances(app_name)
            self._send_json(200, {"application": {"name": app_name, "instance": instances}})
        elif path == "/health" or path == "/actuator/health":
            self._send_json(200, {"status": "UP", "service": "eureka-server"})
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_POST(self):
        path = self.path.split('?')[0].rstrip('/')
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else b'{}'
        try:
            data = json.loads(body.decode('utf-8'))
        except Exception:
            data = {}

        if path.startswith("/eureka/apps/"):
            parts = path.split('/')
            app_name = parts[3].upper()
            instance = registry.register(app_name, data)
            self._send_json(204, instance)
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_PUT(self):
        path = self.path.split('?')[0].rstrip('/')
        if path.startswith("/eureka/apps/"):
            parts = path.split('/')
            if len(parts) >= 5:
                app_name = parts[3].upper()
                instance_id = parts[4]
                success = registry.renew_heartbeat(app_name, instance_id)
                if success:
                    self.send_response(200)
                    self.end_headers()
                    return
        self._send_json(404, {"error": "Instance not found"})

    def do_DELETE(self):
        path = self.path.split('?')[0].rstrip('/')
        if path.startswith("/eureka/apps/"):
            parts = path.split('/')
            if len(parts) >= 5:
                app_name = parts[3].upper()
                instance_id = parts[4]
                registry.deregister(app_name, instance_id)
                self.send_response(200)
                self.end_headers()
                return
        self._send_json(404, {"error": "Instance not found"})

def create_eureka_server(port: int = 8761):
    server = HTTPServer(('127.0.0.1', port), EurekaHandler)
    return server

if __name__ == "__main__":
    server = create_eureka_server(8761)
    print("Eureka Discovery Server started on port 8761")
    server.serve_forever()
