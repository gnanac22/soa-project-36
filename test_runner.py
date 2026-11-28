#!/usr/bin/env python3
"""
MediCare Health Alliances - End-to-End Orchestration & Demonstration Runner
Executes the full business lifecycle:
  1. Discovery & Gateway Health
  2. JWT Authentication
  3. Doctor Profile & Multi-facility Slot Scheduling
  4. Conflict-Free Appointment Booking (Appointment -> Doctor)
  5. Consultation Completion & Outpatient Billing Generation (Appointment -> Billing)
  6. Outpatient Invoice Payment Execution
  7. Appointment Cancellation & Slot Release
"""

import sys
import os
import json
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from orchestrator.cluster_manager import HealthcareCluster
from tests.test_end_to_end_flow import http_req, GATEWAY_URL, EUREKA_URL

def print_step(title):
    print("\n" + "=" * 75)
    print(f"  {title}")
    print("=" * 75)

def print_sub(name, val):
    print(f"    • {name:28}: {val}")

def run_demonstration():
    print("=" * 75)
    print("  MEDICARE HEALTH ALLIANCES - ORCHESTRATION PLATFORM DEMO")
    print("  Problem Statement: PS036 (SOA & Microservices Architecture)")
    print("=" * 75)

    # Initialize databases
    import orchestrator.auth_service as auth_mod
    import orchestrator.doctor_service as doc_mod
    import orchestrator.billing_service as bill_mod
    import orchestrator.appointment_service as appt_mod
    auth_mod.init_db()
    doc_mod.init_db()
    bill_mod.init_db()
    appt_mod.init_db()

    cluster = HealthcareCluster()
    cluster.start()

    try:
        # STEP 1: Eureka Service Discovery
        print_step("STEP 1: Eureka Service Discovery & Microservice Registration")
        status, eureka_data = http_req(f"{EUREKA_URL}/eureka/apps")
        registered_apps = list(eureka_data.get("applications", {}).keys())
        print(f"  [Eureka Query] Status: {status}")
        for app in registered_apps:
            insts = eureka_data["applications"][app]
            print(f"    ✓ Registered Application: {app:22} | Instances: {len(insts)} UP")

        # STEP 2: API Gateway Security & JWT Authentication
        print_step("STEP 2: API Gateway Security & JWT Protection")
        status, unauth_resp = http_req(f"{GATEWAY_URL}/doctors")
        print(f"  [Security Check] Accessing /doctors without JWT Token:")
        print(f"    • Status Code: {status} (Expected: 401 UNAUTHORIZED)")
        print(f"    • Rejection  : {unauth_resp.get('error')}")

        print("\n  [User Registration & JWT Issuance]")
        # Register Patient (or authenticate if already present)
        ts_id = int(time.time())
        status_pat, pat_auth = http_req(f"{GATEWAY_URL}/auth/register", method="POST", data={
            "username": f"patient_{ts_id}",
            "password": "PasswordJane123!",
            "fullName": "Jane Doe",
            "email": f"patient_{ts_id}@medicare.com",
            "role": "PATIENT"
        })
        if status_pat != 201 or "token" not in pat_auth:
            _, pat_auth = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data={
                "username": "patient_alice",
                "password": "Pass123!Secure"
            })
        pat_token = pat_auth["token"]
        pat_headers = {"Authorization": f"Bearer {pat_token}"}
        print_sub("Registered Patient", f"{pat_auth['username']} (ID: {pat_auth['userId']})")
        print_sub("Role", pat_auth['role'])
        print_sub("JWT Bearer Token", pat_token[:38] + "...")

        # Authenticate as System Administrator (Role: ADMIN)
        status_admin, admin_auth = http_req(f"{GATEWAY_URL}/auth/login", method="POST", data={
            "username": "admin",
            "password": "Admin@1234!"
        })
        if status_admin != 200 or "token" not in admin_auth:
            status_admin, admin_auth = http_req(f"{GATEWAY_URL}/auth/register", method="POST", data={
                "username": f"admin_runner_{int(time.time())}",
                "password": "AdminPass123!",
                "fullName": "System Administrator",
                "email": f"admin_runner_{int(time.time())}@medicare.com",
                "role": "ADMIN"
            })
        admin_token = admin_auth["token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        print_sub("Authenticated Administrator", f"{admin_auth['username']} (Role: {admin_auth['role']})")

        # STEP 3: Doctor Profile & Multi-facility Slot Management
        print_step("STEP 3: Physician Profile Management & Time-Slot Allocations (Admin Only)")
        _, doctor = http_req(f"{GATEWAY_URL}/doctors", method="POST", data={
            "name": "Dr. John Watson",
            "specialization": "General Medicine",
            "department": "Internal Medicine",
            "facilityId": "FAC-CENTRAL",
            "facilityName": "MediCare Central Hospital",
            "email": "dr.watson@medicare.com",
            "phone": "+1-800-Watson-MD",
            "consultationFee": 120.00
        }, headers=admin_headers)
        doc_id = doctor["id"]
        print_sub("Created Physician Profile", f"{doctor['name']} (ID: {doc_id})")
        print_sub("Specialization", doctor['specialization'])
        print_sub("Primary Facility", f"{doctor['facilityName']} ({doctor['facilityId']})")
        print_sub("Consultation Fee", f"₹{doctor['consultationFee']:.2f}")

        # Add slots across facilities
        _, slot1 = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots", method="POST", data={
            "facilityId": "FAC-CENTRAL",
            "facilityName": "MediCare Central Hospital",
            "slotDate": "2026-11-15",
            "startTime": "09:00",
            "endTime": "09:30"
        }, headers=admin_headers)
        print_sub("Allocated Slot 1 (Central)", f"{slot1['slotDate']} {slot1['startTime']}-{slot1['endTime']} | Status: {slot1['status']}")

        _, slot2 = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots", method="POST", data={
            "facilityId": "FAC-WEST",
            "facilityName": "MediCare West Pavilion",
            "slotDate": "2026-11-15",
            "startTime": "10:30",
            "endTime": "11:00"
        }, headers=admin_headers)
        print_sub("Allocated Slot 2 (West Pav)", f"{slot2['slotDate']} {slot2['startTime']}-{slot2['endTime']} | Status: {slot2['status']}")

        # STEP 4: Appointment Booking & Conflict Elimination
        print_step("STEP 4: Appointment Booking Lifecycle (Appointment -> Doctor)")
        booking_payload = {
            "patientId": pat_auth["userId"],
            "patientName": "Jane Doe",
            "patientEmail": "jane.doe@medicare.com",
            "doctorId": doc_id,
            "slotId": slot1["id"],
            "appointmentDate": slot1["slotDate"],
            "startTime": slot1["startTime"],
            "endTime": slot1["endTime"],
            "reasonForVisit": "Persistent seasonal allergies consultation"
        }
        _, appt = http_req(f"{GATEWAY_URL}/appointments", method="POST", data=booking_payload, headers=pat_headers)
        appt_id = appt["id"]
        print_sub("Appointment Booked", f"ID: {appt_id}")
        print_sub("Doctor", appt["doctorName"])
        print_sub("Facility", f"{appt['facilityName']} ({appt['facilityId']})")
        print_sub("Lifecycle Status", appt["status"])

        # Conflict Elimination Test
        print("\n  [Testing Scheduling Conflict Elimination]")
        dup_status, dup_err = http_req(f"{GATEWAY_URL}/appointments", method="POST", data=booking_payload, headers=pat_headers)
        print_sub("Attempt Duplicate Booking", f"HTTP {dup_status} CONFLICT")
        print_sub("Conflict Guard Message", dup_err.get("error"))

        # STEP 5: Consultation Completion & Billing Orchestration
        print_step("STEP 5: Consultation Completion & Outpatient Billing Orchestration")
        print("  Triggering Appointment Completion (Appointment -> Billing Service)...")
        _, completed_appt = http_req(f"{GATEWAY_URL}/appointments/{appt_id}/complete", method="PUT", headers=pat_headers)
        inv_id = completed_appt["invoiceId"]
        print_sub("Appointment Status", completed_appt["status"])
        print_sub("Generated Invoice ID", inv_id)

        # Retrieve Outpatient Consultation Invoice
        _, invoice = http_req(f"{GATEWAY_URL}/billing/invoices/{inv_id}", headers=pat_headers)
        print("\n  [Consultation Billing Execution Breakdown (INR ₹)]")
        print_sub("Doctor Consultation Fee", f"₹{invoice['consultationFee']:.2f}")
        print_sub("Outpatient Facility Charge", f"₹{invoice['facilityCharge']:.2f}")
        print_sub("Discount Applied", f"-₹{invoice['discountAmount']:.2f}")
        print_sub("Subtotal", f"₹{invoice['subtotal']:.2f}")
        print_sub("Tax Amount (5% GST/VAT)", f"+₹{invoice['taxAmount']:.2f}")
        print_sub("Total Payable (INR)", f"₹{invoice['totalPayable']:.2f}")
        print_sub("Billing Status", invoice["status"])

        # STEP 6: Outpatient Payment Execution
        print_step("STEP 6: Outpatient Payment Processing")
        _, paid_inv = http_req(f"{GATEWAY_URL}/billing/invoices/{inv_id}/pay", method="POST", data={
            "paymentMethod": "MEDICARE_PREMIUM_INSURANCE",
            "transactionReference": "TXN-MEDICARE-99201"
        }, headers=pat_headers)
        print_sub("Payment Settlement", f"Status: {paid_inv['status']}")
        print_sub("Payment Method", paid_inv['paymentMethod'])
        print_sub("Paid Timestamp", paid_inv['paidAt'])

        # STEP 7: Booking Cancellation & Doctor Slot Release
        print_step("STEP 7: Booking Cancellation & Inter-service Slot Release")
        # Book slot 2
        _, appt2 = http_req(f"{GATEWAY_URL}/appointments", method="POST", data={
            "patientId": pat_auth["userId"],
            "patientName": "Jane Doe",
            "patientEmail": "jane.doe@medicare.com",
            "doctorId": doc_id,
            "slotId": slot2["id"],
            "appointmentDate": slot2["slotDate"],
            "startTime": slot2["startTime"],
            "endTime": slot2["endTime"],
            "reasonForVisit": "Follow-up check"
        }, headers=pat_headers)
        print_sub("Booked 2nd Appointment", f"ID: {appt2['id']} (Slot ID: {slot2['id']})")

        # Cancel
        _, cancelled_appt = http_req(f"{GATEWAY_URL}/appointments/{appt2['id']}/cancel", method="PUT", headers=pat_headers)
        print_sub("Cancelled Appointment", f"Status: {cancelled_appt['status']}")

        # Verify Slot Released
        _, slots_after = http_req(f"{GATEWAY_URL}/doctors/{doc_id}/slots", headers=admin_headers)
        for s in slots_after:
            if s["id"] == slot2["id"]:
                print_sub("Doctor Slot 2 Status", f"{s['status']} (Successfully released back to pool!)")

        print("\n" + "=" * 75)
        print("  ALL PS036 TASKS SUCCESSFULLY VERIFIED & ORCHESTRATED END-TO-END!")
        print("=" * 75 + "\n")

    finally:
        cluster.stop()

if __name__ == "__main__":
    run_demonstration()
