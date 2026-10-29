# MediCare Health Alliances: Healthcare Scheduling & Outpatient Billing Orchestration Platform
**Project Identifier:** PS036 | **Architecture:** Service-Oriented Architecture (SOA) & Microservices

---

## 🏥 Business Use Case & Domain Overview

**MediCare Health Alliances** requires a digitized patient consultation and scheduling platform to coordinate doctor availability schedules, appointment bookings, and outpatient consultation billing. MediCare must:
1. **Eliminate scheduling conflicts** across medical facilities and doctor timetables.
2. **Automate physician time-slot allocations** across clinical departments and health pavilions.
3. **Generate outpatient consultation invoices** accurately computing consultation fees, facility surcharges, and taxes upon consultation completion.
4. **Mandate separate, loosely-coupled microservices** for:
   - Physician profile management (`Doctor Service`)
   - Appointment booking lifecycles (`Appointment Service`)
   - Billing calculation execution (`Billing Service`)
   - Edge security & intelligent proxy routing (`API Gateway`)
   - Token-based identity safeguarding (`Auth Service`)
   - Dynamic instance registry & discovery (`Eureka Server`)

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    Client["Client / Web UI / Mobile App / Postman"] -->|HTTP / REST + Bearer JWT| Gateway["API Gateway (Port 8080)<br/>• Route Matching<br/>• JWT Validation Filter<br/>• Client Load Balancing"]
    
    subgraph Registry["Service Discovery"]
        Eureka["Netflix Eureka Server (Port 8761)<br/>• Heartbeat Monitoring<br/>• Dynamic Registry"]
    end

    Gateway -.->|Heartbeat & App Query| Eureka
    
    subgraph CoreServices["Clinical Microservices Cluster"]
        AuthSrv["Auth Service (Port 8081)<br/>• BCrypt Password Hashing<br/>• HMAC-SHA256 JWT Issuing<br/>• User Roles (PATIENT, DOCTOR, ADMIN)"]
        
        DocSrv["Doctor Service (Port 8082)<br/>• Physician Profiles<br/>• Multi-Facility Time Slots<br/>• Atomic Slot Reservation & Release"]
        
        ApptSrv["Appointment Service (Port 8083)<br/>• Booking Lifecycle Orchestration<br/>• Patient Conflict Elimination<br/>• Feign Client Orchestrator"]
        
        BillSrv["Billing Service (Port 8084)<br/>• Outpatient Fee Calculation<br/>• Consultation Invoicing (5% VAT)<br/>• Payment Settlement Execution"]
    end

    Gateway -->|/auth/**| AuthSrv
    Gateway -->|/doctors/**| DocSrv
    Gateway -->|/appointments/**| ApptSrv
    Gateway -->|/billing/**| BillSrv

    AuthSrv -.->|Register Instance| Eureka
    DocSrv -.->|Register Instance| Eureka
    ApptSrv -.->|Register Instance| Eureka
    BillSrv -.->|Register Instance| Eureka

    %% Inter-service communication
    ApptSrv ==>|1. Lock Slot / Verify Doc| DocSrv
    ApptSrv ==>|2. Generate Consultation Invoice| BillSrv
    ApptSrv -.->|3. Release Slot on Cancel| DocSrv
```

---

## 📋 PS036 Task Compliance Matrix

| Required Task | Implementation Location | Verification Status |
| :--- | :--- | :---: |
| **Implement JWT Authentication** | `auth-service/` (`JwtUtil`, `SecurityConfig`), `api-gateway/` (`AuthenticationFilter`), `orchestrator/jwt_util.py` | ✅ Verified |
| **Route APIs through API Gateway** | `api-gateway/` (`application.yml`, `RouterValidator`), `orchestrator/api_gateway.py` | ✅ Verified |
| **Use Eureka Service Discovery** | `eureka-server/`, `@EnableEurekaServer`, Eureka client configs on all services, `orchestrator/eureka_server.py` | ✅ Verified |
| **Enable Load Balancing** | Spring Cloud LoadBalancer (`lb://SERVICE-NAME`), Round-Robin discovery client in `orchestrator/eureka_client.py` | ✅ Verified |
| **Inter-Service Communication** | `Appointment -> Doctor` (slot locking/release) & `Appointment -> Billing` (invoice generation) via OpenFeign / HTTP | ✅ Verified |
| **Booking & Schedule APIs** | Complete CRUD APIs in `DoctorController`, `AppointmentController`, `BillingController` | ✅ Verified |
| **Unit & Integration Testing** | Full JUnit 5 test classes per service + automated end-to-end Python test suite (`12/12 passing`) | ✅ Verified |
| **Deploy Application** | `docker-compose.yml`, individual `Dockerfile`s, Kubernetes manifests (`k8s/deployment.yaml`), and `run_services.py` | ✅ Verified |

---

## 🔄 Inter-Service Orchestration Workflow

### 1. Appointment Booking & Conflict Elimination (`Appointment -> Doctor`)
```mermaid
sequenceDiagram
    autonumber
    actor Patient
    participant Gateway as API Gateway
    participant Appt as Appointment Service
    participant Doc as Doctor Service

    Patient->>Gateway: POST /appointments (with Bearer JWT)
    Gateway->>Gateway: Validate JWT claims (userId, role)
    Gateway->>Appt: Forward request (X-User-Id, X-User-Role)
    Appt->>Appt: Check Patient Overlapping Appointments
    alt Patient has conflicting booking
        Appt-->>Patient: 409 Conflict ("Patient already has an appointment during this window")
    end
    Appt->>Doc: GET /doctors/{id} (Verify doctor exists & fee)
    Appt->>Doc: PUT /doctors/{id}/slots/{slotId}/book (Atomic lock)
    alt Doctor Slot is already BOOKED
        Doc-->>Appt: 409 Conflict
        Appt-->>Patient: 409 Conflict ("Time slot is unavailable")
    else Doctor Slot is AVAILABLE
        Doc-->>Appt: 200 OK (Slot status = BOOKED)
        Appt->>Appt: Save Appointment (status = CONFIRMED)
        Appt-->>Patient: 201 Created (Appointment Details)
    end
```

### 2. Consultation Completion & Outpatient Invoicing (`Appointment -> Billing`)
```mermaid
sequenceDiagram
    autonumber
    actor Doctor
    participant Gateway as API Gateway
    participant Appt as Appointment Service
    participant Doc as Doctor Service
    participant Bill as Billing Service

    Doctor->>Gateway: PUT /appointments/{id}/complete
    Gateway->>Appt: Forward completion trigger
    Appt->>Doc: GET /doctors/{doctorId} (Fetch consultation fee)
    Appt->>Bill: POST /billing/invoices (Create Consultation Invoice)
    Note over Bill: subtotal = fee + facilityCharge - discount<br/>tax = subtotal * 0.05<br/>total = subtotal + tax
    Bill->>Bill: Save Invoice (status = UNPAID)
    Bill-->>Appt: 201 Created (Invoice details)
    Appt->>Appt: Update Appointment (status = COMPLETED, invoiceId)
    Appt-->>Doctor: 200 OK (Appointment completed + invoice link)
```

### 3. Outpatient Consultation Billing Calculation Formula
$$\text{Subtotal} = \max\Big(0, \text{Consultation Fee} + \text{Facility Charge} - \text{Discount Amount}\Big)$$
$$\text{Tax Amount} = \text{Round}\Big(\text{Subtotal} \times 0.05, 2\Big)$$
$$\text{Total Payable} = \text{Subtotal} + \text{Tax Amount}$$

---

## 🚀 Running the Project

The project provides dual-stack execution:
- **Stack 1 (Instant Zero-Dependency Execution):** Runs the full microservices cluster using Python standard library right on this machine!
- **Stack 2 (Enterprise Spring Cloud):** Full Java 17 multi-module Spring Boot project with Docker and Kubernetes configurations.

### Option 1: Live Demonstration & Test Runner (Instant)
To run the automated end-to-end orchestration demo:
```bash
python3 test_runner.py
```

To run all unit and integration test suites:
```bash
python3 -m unittest discover tests
```

To start the 6 microservices cluster in background daemon mode:
```bash
python3 run_services.py
```

### Option 2: Docker Compose Deployment
```bash
docker compose up --build
```
This builds and launches:
- `medicare-eureka-server` on `8761`
- `medicare-api-gateway` on `8080`
- `medicare-auth-service` on `8081`
- `medicare-doctor-service` on `8082`
- `medicare-appointment-service` on `8083`
- `medicare-billing-service` on `8084`

### Option 3: Java & Maven Multi-Module Build
```bash
# Build all microservices
mvn clean package -DskipTests

# Run Eureka Server
cd eureka-server && mvn spring-boot:run

# Run Auth Service
cd ../auth-service && mvn spring-boot:run

# Run Doctor Service
cd ../doctor-service && mvn spring-boot:run

# Run Billing Service
cd ../billing-service && mvn spring-boot:run

# Run Appointment Service
cd ../appointment-service && mvn spring-boot:run

# Run API Gateway
cd ../api-gateway && mvn spring-boot:run
```

### Option 4: Kubernetes Cluster Deployment
```bash
kubectl apply -f k8s/deployment.yaml
```

---

## 📡 Complete REST API Documentation

### 1. Authentication Service (`/auth`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `POST` | `/auth/register` | Register new user (`PATIENT`, `DOCTOR`, `ADMIN`) | No |
| `POST` | `/auth/login` | Authenticate and obtain JWT Bearer token | No |
| `GET` | `/auth/validate` | Verify JWT token signature and decode user claims | Yes (Bearer) |

### 2. Doctor Service (`/doctors`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `POST` | `/doctors` | Create new physician profile | Yes (Bearer) |
| `GET` | `/doctors` | Query doctors (filters: `specialization`, `facilityId`) | Yes (Bearer) |
| `GET` | `/doctors/{id}` | Get physician profile by ID | Yes (Bearer) |
| `PUT` | `/doctors/{id}` | Update doctor details | Yes (Bearer) |
| `POST` | `/doctors/{id}/slots` | Allocate availability time slots across facilities | Yes (Bearer) |
| `GET` | `/doctors/{id}/slots` | Query doctor slots (filters: `date`, `status`) | Yes (Bearer) |
| `PUT` | `/doctors/{id}/slots/{slotId}/book` | Atomically reserve slot (called by Appointment Service) | Yes (Bearer) |
| `PUT` | `/doctors/{id}/slots/{slotId}/release` | Release slot on cancellation | Yes (Bearer) |

### 3. Appointment Service (`/appointments`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `POST` | `/appointments` | Book appointment (invokes Doctor Service to lock slot) | Yes (Bearer) |
| `GET` | `/appointments` | List appointments (filters: `patientId`, `doctorId`, `status`) | Yes (Bearer) |
| `GET` | `/appointments/{id}` | Get appointment summary | Yes (Bearer) |
| `GET` | `/appointments/{id}/details` | Hydrate aggregate: Appointment + Doctor + Billing Invoice | Yes (Bearer) |
| `PUT` | `/appointments/{id}/complete` | Mark consultation completed (invokes Billing Service) | Yes (Bearer) |
| `PUT` | `/appointments/{id}/cancel` | Cancel booking & release doctor slot | Yes (Bearer) |

### 4. Billing Service (`/billing`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `POST` | `/billing/invoices` | Generate consultation invoice (called by Appointment Service) | Yes (Bearer) |
| `GET` | `/billing/invoices` | List invoices (filters: `patientId`, `status`) | Yes (Bearer) |
| `GET` | `/billing/invoices/{id}` | Retrieve invoice by ID | Yes (Bearer) |
| `GET` | `/billing/invoices/appointment/{appointmentId}` | Retrieve invoice for specific appointment | Yes (Bearer) |
| `POST` | `/billing/invoices/{id}/pay` | Settle consultation invoice payment | Yes (Bearer) |

---

## 🧪 Automated Test Results

The platform has been validated with both unit tests and end-to-end integration test suites:

```text
======================================================================
TEST SUITE SUMMARY:
----------------------------------------------------------------------
tests/test_jwt_auth.py:
  ✓ test_jwt_generation_and_verification ....................... PASSED
  ✓ test_jwt_tampering_detection ............................... PASSED
  ✓ test_jwt_expiration ........................................ PASSED

tests/test_doctor_service.py:
  ✓ test_doctor_and_slot_lifecycle ............................. PASSED

tests/test_billing_service.py:
  ✓ test_fee_calculation_and_invoice_persistence ............... PASSED

tests/test_end_to_end_flow.py:
  ✓ test_01_eureka_service_discovery ........................... PASSED
  ✓ test_02_gateway_jwt_protection ............................. PASSED
  ✓ test_03_auth_and_jwt_issuance .............................. PASSED
  ✓ test_04_doctor_schedule_and_slot_management ................ PASSED
  ✓ test_05_appointment_booking_and_conflict_elimination ....... PASSED
  ✓ test_06_consultation_completion_and_billing_orchestration .. PASSED
  ✓ test_07_cancellation_and_slot_release ...................... PASSED
----------------------------------------------------------------------
Total: 12 passed, 0 failed (100% SUCCESS)
```

---

## 📦 Project File Structure

```text
healthcare soa project/
├── pom.xml                                     # Multi-module root Maven POM
├── docker-compose.yml                           # Docker container orchestration
├── README.md                                   # Comprehensive platform documentation
├── test_runner.py                              # Colorized demo & end-to-end runner
├── run_services.py                             # 1-click microservices launcher
├── postman_collection.json                     # Ready-to-import Postman collection
├── k8s/
│   └── deployment.yaml                         # Kubernetes production manifests
├── eureka-server/                              # Port 8761: Netflix Eureka Discovery
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/...
├── api-gateway/                                # Port 8080: Gateway + JWT Filter + Load Balancing
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/...
├── auth-service/                               # Port 8081: JWT Authentication & User Registry
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/...
├── doctor-service/                             # Port 8082: Physician Profiles & Schedules
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/...
├── appointment-service/                        # Port 8083: Booking Lifecycle & Feign Orchestrator
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/...
├── billing-service/                            # Port 8084: Outpatient Billing & Invoicing
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/...
├── orchestrator/                               # Standalone Zero-Dependency Python Runner
│   ├── cluster_manager.py
│   ├── eureka_server.py
│   ├── eureka_client.py
│   ├── api_gateway.py
│   ├── auth_service.py
│   ├── doctor_service.py
│   ├── appointment_service.py
│   ├── billing_service.py
│   ├── jwt_util.py
│   └── transport.py
└── tests/                                      # Unit & Integration Test Suites
    ├── test_jwt_auth.py
    ├── test_doctor_service.py
    ├── test_billing_service.py
    └── test_end_to_end_flow.py
```
