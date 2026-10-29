package com.medicare.appointment.service;

import com.medicare.appointment.client.BillingClient;
import com.medicare.appointment.client.DoctorClient;
import com.medicare.appointment.dto.*;
import com.medicare.appointment.model.Appointment;
import com.medicare.appointment.model.AppointmentStatus;
import com.medicare.appointment.repository.AppointmentRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

@Service
public class AppointmentService {

    private final AppointmentRepository appointmentRepository;
    private final DoctorClient doctorClient;
    private final BillingClient billingClient;

    public AppointmentService(AppointmentRepository appointmentRepository,
                              DoctorClient doctorClient,
                              BillingClient billingClient) {
        this.appointmentRepository = appointmentRepository;
        this.doctorClient = doctorClient;
        this.billingClient = billingClient;
    }

    @Transactional
    public Appointment bookAppointment(AppointmentRequest request) {
        // 1. Conflict Elimination: Verify patient has no conflicting overlapping appointment
        boolean hasConflict = appointmentRepository
                .existsByPatientIdAndAppointmentDateAndStatusNotAndStartTimeLessThanAndEndTimeGreaterThan(
                        request.getPatientId(),
                        request.getAppointmentDate(),
                        AppointmentStatus.CANCELLED,
                        request.getEndTime(),
                        request.getStartTime()
                );

        if (hasConflict) {
            throw new IllegalStateException("Scheduling Conflict: Patient already has an appointment booked during this time window.");
        }

        // 2. Fetch Doctor details
        DoctorDto doctor = doctorClient.getDoctorById(request.getDoctorId());
        if (doctor == null) {
            throw new IllegalArgumentException("Doctor not found with ID: " + request.getDoctorId());
        }

        // 3. Create initial appointment record
        Appointment appointment = new Appointment();
        appointment.setPatientId(request.getPatientId());
        appointment.setPatientName(request.getPatientName());
        appointment.setPatientEmail(request.getPatientEmail());
        appointment.setDoctorId(doctor.getId());
        appointment.setDoctorName(doctor.getName());
        appointment.setFacilityId(doctor.getFacilityId());
        appointment.setFacilityName(doctor.getFacilityName());
        appointment.setSlotId(request.getSlotId());
        appointment.setAppointmentDate(request.getAppointmentDate());
        appointment.setStartTime(request.getStartTime());
        appointment.setEndTime(request.getEndTime());
        appointment.setReasonForVisit(request.getReasonForVisit());
        appointment.setStatus(AppointmentStatus.CONFIRMED);

        Appointment savedAppointment = appointmentRepository.save(appointment);

        // 4. Inter-Service Communication (Appointment -> Doctor): Lock the slot atomically
        try {
            doctorClient.bookSlot(doctor.getId(), request.getSlotId(), Map.of("appointmentId", savedAppointment.getId()));
        } catch (Exception e) {
            // Roll back appointment if slot reservation failed
            appointmentRepository.delete(savedAppointment);
            throw new IllegalStateException("Could not reserve time slot: " + e.getMessage());
        }

        return savedAppointment;
    }

    public List<Appointment> getAppointments(Long patientId, Long doctorId, AppointmentStatus status) {
        if (patientId != null) {
            return appointmentRepository.findByPatientId(patientId);
        } else if (doctorId != null) {
            return appointmentRepository.findByDoctorId(doctorId);
        } else if (status != null) {
            return appointmentRepository.findByStatus(status);
        }
        return appointmentRepository.findAll();
    }

    public Appointment getAppointmentById(Long id) {
        return appointmentRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Appointment not found with ID: " + id));
    }

    public AppointmentResponse getAppointmentDetails(Long id) {
        Appointment appointment = getAppointmentById(id);
        DoctorDto doctor = null;
        try {
            doctor = doctorClient.getDoctorById(appointment.getDoctorId());
        } catch (Exception ignored) {}

        InvoiceDto invoice = null;
        if (appointment.getInvoiceId() != null) {
            try {
                invoice = billingClient.getInvoiceById(appointment.getInvoiceId());
            } catch (Exception ignored) {}
        }

        return new AppointmentResponse(appointment, doctor, invoice);
    }

    @Transactional
    public Appointment completeAppointment(Long id) {
        Appointment appointment = getAppointmentById(id);

        if (appointment.getStatus() == AppointmentStatus.COMPLETED) {
            return appointment;
        }

        if (appointment.getStatus() == AppointmentStatus.CANCELLED) {
            throw new IllegalStateException("Cannot complete a cancelled appointment");
        }

        // Fetch Doctor to get current consultation fee
        DoctorDto doctor = doctorClient.getDoctorById(appointment.getDoctorId());
        BigDecimal fee = doctor.getConsultationFee() != null ? doctor.getConsultationFee() : new BigDecimal("100.00");
        BigDecimal facilityCharge = new BigDecimal("25.00"); // Standard outpatient facility surcharge
        BigDecimal discount = BigDecimal.ZERO;

        // Inter-Service Communication (Appointment -> Billing): Generate Outpatient Consultation Invoice
        InvoiceCreateRequest invoiceRequest = new InvoiceCreateRequest(
                appointment.getId(),
                appointment.getPatientId(),
                appointment.getPatientName(),
                appointment.getDoctorId(),
                appointment.getDoctorName(),
                appointment.getFacilityId(),
                fee,
                facilityCharge,
                discount
        );

        InvoiceDto invoice = billingClient.createInvoice(invoiceRequest);
        appointment.setInvoiceId(invoice.getId());
        appointment.setStatus(AppointmentStatus.COMPLETED);
        appointment.setUpdatedAt(LocalDateTime.now());

        return appointmentRepository.save(appointment);
    }

    @Transactional
    public Appointment cancelAppointment(Long id) {
        Appointment appointment = getAppointmentById(id);

        if (appointment.getStatus() == AppointmentStatus.COMPLETED) {
            throw new IllegalStateException("Cannot cancel an already completed appointment");
        }

        // Inter-Service Communication (Appointment -> Doctor): Release doctor slot
        try {
            doctorClient.releaseSlot(appointment.getDoctorId(), appointment.getSlotId());
        } catch (Exception ignored) {}

        appointment.setStatus(AppointmentStatus.CANCELLED);
        appointment.setUpdatedAt(LocalDateTime.now());
        return appointmentRepository.save(appointment);
    }
}
