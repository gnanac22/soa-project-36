package com.medicare.doctor.repository;

import com.medicare.doctor.model.Doctor;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface DoctorRepository extends JpaRepository<Doctor, Long> {
    List<Doctor> findBySpecializationIgnoreCase(String specialization);
    List<Doctor> findByFacilityId(String facilityId);
    List<Doctor> findBySpecializationIgnoreCaseAndFacilityId(String specialization, String facilityId);
}
