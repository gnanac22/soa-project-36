package com.medicare.doctor.service;

import com.medicare.doctor.dto.DoctorRequest;
import com.medicare.doctor.dto.TimeSlotRequest;
import com.medicare.doctor.model.Doctor;
import com.medicare.doctor.model.SlotStatus;
import com.medicare.doctor.model.TimeSlot;
import com.medicare.doctor.repository.DoctorRepository;
import com.medicare.doctor.repository.TimeSlotRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.util.List;

@Service
public class DoctorService {

    private final DoctorRepository doctorRepository;
    private final TimeSlotRepository timeSlotRepository;

    public DoctorService(DoctorRepository doctorRepository, TimeSlotRepository timeSlotRepository) {
        this.doctorRepository = doctorRepository;
        this.timeSlotRepository = timeSlotRepository;
    }

    public Doctor createDoctor(DoctorRequest request) {
        Doctor doctor = new Doctor(
                request.getName(),
                request.getSpecialization(),
                request.getDepartment(),
                request.getFacilityId(),
                request.getFacilityName(),
                request.getEmail(),
                request.getPhone(),
                request.getConsultationFee()
        );
        return doctorRepository.save(doctor);
    }

    public List<Doctor> getAllDoctors(String specialization, String facilityId) {
        if (specialization != null && !specialization.isBlank() && facilityId != null && !facilityId.isBlank()) {
            return doctorRepository.findBySpecializationIgnoreCaseAndFacilityId(specialization, facilityId);
        } else if (specialization != null && !specialization.isBlank()) {
            return doctorRepository.findBySpecializationIgnoreCase(specialization);
        } else if (facilityId != null && !facilityId.isBlank()) {
            return doctorRepository.findByFacilityId(facilityId);
        }
        return doctorRepository.findAll();
    }

    public Doctor getDoctorById(Long id) {
        return doctorRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Doctor not found with id: " + id));
    }

    public Doctor updateDoctor(Long id, DoctorRequest request) {
        Doctor doctor = getDoctorById(id);
        if (request.getName() != null) doctor.setName(request.getName());
        if (request.getSpecialization() != null) doctor.setSpecialization(request.getSpecialization());
        if (request.getDepartment() != null) doctor.setDepartment(request.getDepartment());
        if (request.getFacilityId() != null) doctor.setFacilityId(request.getFacilityId());
        if (request.getFacilityName() != null) doctor.setFacilityName(request.getFacilityName());
        if (request.getEmail() != null) doctor.setEmail(request.getEmail());
        if (request.getPhone() != null) doctor.setPhone(request.getPhone());
        if (request.getConsultationFee() != null) doctor.setConsultationFee(request.getConsultationFee());
        return doctorRepository.save(doctor);
    }

    public TimeSlot addTimeSlot(Long doctorId, TimeSlotRequest request) {
        Doctor doctor = getDoctorById(doctorId);
        String facilityId = request.getFacilityId() != null ? request.getFacilityId() : doctor.getFacilityId();
        String facilityName = request.getFacilityName() != null ? request.getFacilityName() : doctor.getFacilityName();

        TimeSlot timeSlot = new TimeSlot(
                doctorId,
                facilityId,
                facilityName,
                request.getSlotDate(),
                request.getStartTime(),
                request.getEndTime()
        );
        return timeSlotRepository.save(timeSlot);
    }

    public List<TimeSlot> getTimeSlots(Long doctorId, LocalDate date, SlotStatus status) {
        getDoctorById(doctorId); // verify doctor exists
        if (date != null && status != null) {
            return timeSlotRepository.findByDoctorIdAndSlotDateAndStatus(doctorId, date, status);
        } else if (date != null) {
            return timeSlotRepository.findByDoctorIdAndSlotDate(doctorId, date);
        } else if (status != null) {
            return timeSlotRepository.findByDoctorIdAndStatus(doctorId, status);
        }
        return timeSlotRepository.findByDoctorId(doctorId);
    }

    @Transactional
    public TimeSlot bookTimeSlot(Long doctorId, Long slotId, Long appointmentId) {
        TimeSlot slot = timeSlotRepository.findByIdAndDoctorId(slotId, doctorId)
                .orElseThrow(() -> new IllegalArgumentException("Slot not found for doctor " + doctorId + " with id: " + slotId));

        if (slot.getStatus() != SlotStatus.AVAILABLE) {
            throw new IllegalStateException("Slot " + slotId + " is not available. Current status: " + slot.getStatus());
        }

        slot.setStatus(SlotStatus.BOOKED);
        slot.setBookedAppointmentId(appointmentId);
        return timeSlotRepository.save(slot);
    }

    @Transactional
    public TimeSlot releaseTimeSlot(Long doctorId, Long slotId) {
        TimeSlot slot = timeSlotRepository.findByIdAndDoctorId(slotId, doctorId)
                .orElseThrow(() -> new IllegalArgumentException("Slot not found for doctor " + doctorId + " with id: " + slotId));

        slot.setStatus(SlotStatus.AVAILABLE);
        slot.setBookedAppointmentId(null);
        return timeSlotRepository.save(slot);
    }
}
