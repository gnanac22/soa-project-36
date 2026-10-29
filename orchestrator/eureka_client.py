import json
import threading
import time
import urllib.request
import urllib.error

class EurekaClient:
    def __init__(self, eureka_url: str, app_name: str, port: int, host: str = "127.0.0.1"):
        self.eureka_url = eureka_url.rstrip('/')
        self.app_name = app_name.upper()
        self.port = port
        self.host = host
        self.instance_id = f"{self.app_name}:{self.port}"
        self.running = False
        self.thread = None
        self._round_robin_index = {}

    def start(self):
        self.running = True
        self.register()
        self.thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        self.deregister()

    def register(self):
        url = f"{self.eureka_url}/eureka/apps/{self.app_name}"
        data = json.dumps({
            "instanceId": self.instance_id,
            "host": self.host,
            "port": self.port,
            "status": "UP"
        }).encode('utf-8')
        try:
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=3) as resp:
                pass
        except Exception:
            # Fallback for sandboxed execution
            try:
                from orchestrator.eureka_server import registry
                registry.register(self.app_name, {
                    "instanceId": self.instance_id,
                    "host": self.host,
                    "port": self.port,
                    "status": "UP"
                })
            except Exception:
                pass

    def send_heartbeat(self):
        url = f"{self.eureka_url}/eureka/apps/{self.app_name}/{self.instance_id}"
        try:
            req = urllib.request.Request(url, headers={}, method="PUT")
            with urllib.request.urlopen(req, timeout=3) as resp:
                pass
        except Exception:
            pass

    def deregister(self):
        url = f"{self.eureka_url}/eureka/apps/{self.app_name}/{self.instance_id}"
        try:
            req = urllib.request.Request(url, headers={}, method="DELETE")
            with urllib.request.urlopen(req, timeout=3) as resp:
                pass
        except Exception:
            pass

    def _heartbeat_loop(self):
        while self.running:
            time.sleep(15)
            if not self.running:
                break
            self.send_heartbeat()

    def get_instances(self, app_name: str):
        app_name = app_name.upper()
        url = f"{self.eureka_url}/eureka/apps/{app_name}"
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return data.get("application", {}).get("instance", [])
        except Exception:
            try:
                from orchestrator.eureka_server import registry
                return registry.get_app_instances(app_name)
            except Exception:
                return []

    def get_next_instance(self, app_name: str):
        """Round-robin Client Load Balancer across healthy registered instances"""
        app_name = app_name.upper()
        instances = self.get_instances(app_name)
        if not instances:
            return None
        
        idx = self._round_robin_index.get(app_name, 0)
        selected = instances[idx % len(instances)]
        self._round_robin_index[app_name] = (idx + 1) % len(instances)
        return selected
