package com.medicare.doctor.repository;

import com.medicare.doctor.model.SlotStatus;
import com.medicare.doctor.model.TimeSlot;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

@Repository
public interface TimeSlotRepository extends JpaRepository<TimeSlot, Long> {
    List<TimeSlot> findByDoctorId(Long doctorId);
    List<TimeSlot> findByDoctorIdAndStatus(Long doctorId, SlotStatus status);
    List<TimeSlot> findByDoctorIdAndSlotDate(Long doctorId, LocalDate slotDate);
    List<TimeSlot> findByDoctorIdAndSlotDateAndStatus(Long doctorId, LocalDate slotDate, SlotStatus status);
    Optional<TimeSlot> findByIdAndDoctorId(Long id, Long doctorId);
}
