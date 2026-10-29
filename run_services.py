#!/usr/bin/env python3
"""
MediCare Health Alliances - Microservices Orchestration Engine
Launches Eureka Server, Auth Service, Doctor Service, Billing Service, Appointment Service, and API Gateway.
"""

import sys
import time
import os

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from orchestrator.cluster_manager import HealthcareCluster

def main():
    print("=" * 70)
    print("  MediCare Health Alliances - Healthcare Scheduling & Billing Platform")
    print("  PS036 SOA & Microservices Architecture")
    print("=" * 70)

    cluster = HealthcareCluster()
    cluster.start()

    print("Platform Endpoints:")
    print("  • API Gateway:         http://localhost:8080")
    print("  • Eureka Discovery:    http://localhost:8761")
    print("  • Auth Service:        http://localhost:8081")
    print("  • Doctor Service:      http://localhost:8082")
    print("  • Appointment Service: http://localhost:8083")
    print("  • Billing Service:     http://localhost:8084")
    print("\nPress Ctrl+C to terminate the cluster.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down cluster gracefully...")
        cluster.stop()
        sys.exit(0)

if __name__ == "__main__":
    main()
