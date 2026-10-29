package com.medicare.doctor.controller;

import com.medicare.doctor.dto.DoctorRequest;
import com.medicare.doctor.dto.TimeSlotRequest;
import com.medicare.doctor.model.Doctor;
import com.medicare.doctor.model.SlotStatus;
import com.medicare.doctor.model.TimeSlot;
import com.medicare.doctor.service.DoctorService;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/doctors")
public class DoctorController {

    private final DoctorService doctorService;

    public DoctorController(DoctorService doctorService) {
        this.doctorService = doctorService;
    }

    @PostMapping
    public ResponseEntity<Doctor> createDoctor(@RequestBody DoctorRequest request) {
        Doctor doctor = doctorService.createDoctor(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(doctor);
    }

    @GetMapping
    public ResponseEntity<List<Doctor>> getAllDoctors(
            @RequestParam(required = false) String specialization,
            @RequestParam(required = false) String facilityId) {
        return ResponseEntity.ok(doctorService.getAllDoctors(specialization, facilityId));
    }

    @GetMapping("/{id}")
    public ResponseEntity<Doctor> getDoctorById(@PathVariable Long id) {
        return ResponseEntity.ok(doctorService.getDoctorById(id));
    }

    @PutMapping("/{id}")
    public ResponseEntity<Doctor> updateDoctor(@PathVariable Long id, @RequestBody DoctorRequest request) {
        return ResponseEntity.ok(doctorService.updateDoctor(id, request));
    }

    @PostMapping("/{id}/slots")
    public ResponseEntity<TimeSlot> addTimeSlot(
            @PathVariable Long id,
            @RequestBody TimeSlotRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(doctorService.addTimeSlot(id, request));
    }

    @GetMapping("/{id}/slots")
    public ResponseEntity<List<TimeSlot>> getTimeSlots(
            @PathVariable Long id,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date,
            @RequestParam(required = false) SlotStatus status) {
        return ResponseEntity.ok(doctorService.getTimeSlots(id, date, status));
    }

    @PutMapping("/{id}/slots/{slotId}/book")
    public ResponseEntity<?> bookSlot(
            @PathVariable Long id,
            @PathVariable Long slotId,
            @RequestBody(required = false) Map<String, Long> payload) {
        try {
            Long appointmentId = payload != null ? payload.get("appointmentId") : null;
            TimeSlot booked = doctorService.bookTimeSlot(id, slotId, appointmentId);
            return ResponseEntity.ok(booked);
        } catch (IllegalStateException e) {
            return ResponseEntity.status(HttpStatus.CONFLICT).body(Map.of("error", e.getMessage()));
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("error", e.getMessage()));
        }
    }

    @PutMapping("/{id}/slots/{slotId}/release")
    public ResponseEntity<?> releaseSlot(
            @PathVariable Long id,
            @PathVariable Long slotId) {
        try {
            TimeSlot released = doctorService.releaseTimeSlot(id, slotId);
            return ResponseEntity.ok(released);
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("error", e.getMessage()));
        }
    }

    @GetMapping("/health")
    public ResponseEntity<Map<String, String>> health() {
        return ResponseEntity.ok(Map.of("status", "UP", "service", "doctor-service"));
    }
}
