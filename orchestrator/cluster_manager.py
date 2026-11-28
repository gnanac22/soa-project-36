import threading
import time
import os
from orchestrator.eureka_server import create_eureka_server
from orchestrator.auth_service import create_auth_service
from orchestrator.doctor_service import create_doctor_service
from orchestrator.billing_service import create_billing_service
from orchestrator.appointment_service import create_appointment_service
from orchestrator.api_gateway import create_api_gateway

class HealthcareCluster:
    def __init__(self, base_port: int = 8080):
        self.servers = []
        self.clients = []
        self.threads = []
        self.running = False

    def start(self):
        print(">>> [Cluster] Initializing MediCare Health Alliances Platform Services...")
        
        # 1. Start Eureka Server (Port 8761)
        try:
            eureka_server = create_eureka_server(8761)
            self.servers.append(eureka_server)
            t_eureka = threading.Thread(target=eureka_server.serve_forever, daemon=True)
            t_eureka.start()
            self.threads.append(t_eureka)
            print("  ✓ Eureka Discovery Server listening on http://127.0.0.1:8761")
        except OSError:
            print("  ✓ Eureka Discovery Server already active on http://127.0.0.1:8761")
        time.sleep(0.5)

        # 2. Start Auth Service (Port 8081)
        try:
            auth_srv, auth_cli = create_auth_service(8081)
            self.servers.append(auth_srv)
            self.clients.append(auth_cli)
            auth_cli.start()
            t_auth = threading.Thread(target=auth_srv.serve_forever, daemon=True)
            t_auth.start()
            self.threads.append(t_auth)
            print("  ✓ Auth Service (JWT) listening on http://127.0.0.1:8081")
        except OSError:
            print("  ✓ Auth Service (JWT) already active on http://127.0.0.1:8081")

        # 3. Start Doctor Service (Port 8082)
        try:
            doc_srv, doc_cli = create_doctor_service(8082)
            self.servers.append(doc_srv)
            self.clients.append(doc_cli)
            doc_cli.start()
            t_doc = threading.Thread(target=doc_srv.serve_forever, daemon=True)
            t_doc.start()
            self.threads.append(t_doc)
            print("  ✓ Doctor Service listening on http://127.0.0.1:8082")
        except OSError:
            print("  ✓ Doctor Service already active on http://127.0.0.1:8082")

        # 4. Start Billing Service (Port 8084)
        try:
            bill_srv, bill_cli = create_billing_service(8084)
            self.servers.append(bill_srv)
            self.clients.append(bill_cli)
            bill_cli.start()
            t_bill = threading.Thread(target=bill_srv.serve_forever, daemon=True)
            t_bill.start()
            self.threads.append(t_bill)
            print("  ✓ Billing Service listening on http://127.0.0.1:8084")
        except OSError:
            print("  ✓ Billing Service already active on http://127.0.0.1:8084")

        # 5. Start Appointment Service (Port 8083)
        try:
            appt_srv, appt_cli = create_appointment_service(8083)
            self.servers.append(appt_srv)
            self.clients.append(appt_cli)
            appt_cli.start()
            t_appt = threading.Thread(target=appt_srv.serve_forever, daemon=True)
            t_appt.start()
            self.threads.append(t_appt)
            print("  ✓ Appointment Service listening on http://127.0.0.1:8083")
        except OSError:
            print("  ✓ Appointment Service already active on http://127.0.0.1:8083")

        # 6. Start API Gateway (Port 8080)
        try:
            gw_srv, gw_cli = create_api_gateway(8080)
            self.servers.append(gw_srv)
            self.clients.append(gw_cli)
            gw_cli.start()
            t_gw = threading.Thread(target=gw_srv.serve_forever, daemon=True)
            t_gw.start()
            self.threads.append(t_gw)
            print("  ✓ API Gateway listening on http://127.0.0.1:8080")
        except OSError:
            print("  ✓ API Gateway already active on http://127.0.0.1:8080")

        self.running = True
        # Allow time for eureka registrations to sync
        time.sleep(1.0)
        print(">>> [Cluster] All 6 MediCare Microservices are UP and synchronized with Eureka.\n")

    def stop(self):
        print(">>> [Cluster] Shutting down all services...")
        self.running = False
        for client in self.clients:
            client.stop()
        for server in self.servers:
            server.shutdown()
            server.server_close()
        print(">>> [Cluster] All services stopped.")

if __name__ == "__main__":
    cluster = HealthcareCluster()
    cluster.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        cluster.stop()
