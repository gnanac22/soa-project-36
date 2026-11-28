package com.medicare.doctor.model;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "doctors")
public class Doctor {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private String specialization;

    @Column(nullable = false)
    private String department;

    @Column(nullable = false)
    private String facilityId;

    @Column(nullable = false)
    private String facilityName;

    @Column(nullable = false)
    private String email;

    private String phone;

    @Column(nullable = false)
    private BigDecimal consultationFee;

    private String status = "ACTIVE";

    @OneToMany(cascade = CascadeType.ALL, fetch = FetchType.LAZY)
    @JoinColumn(name = "doctorId")
    private java.util.List<TimeSlot> timeSlots = new java.util.ArrayList<>();

    public Doctor() {}

    public Doctor(String name, String specialization, String department, String facilityId,
                  String facilityName, String email, String phone, BigDecimal consultationFee) {
        this.name = name;
        this.specialization = specialization;
        this.department = department;
        this.facilityId = facilityId;
        this.facilityName = facilityName;
        this.email = email;
        this.phone = phone;
        this.consultationFee = consultationFee;
        this.status = "ACTIVE";
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getSpecialization() {
        return specialization;
    }

    public void setSpecialization(String specialization) {
        this.specialization = specialization;
    }

    public String getDepartment() {
        return department;
    }

    public void setDepartment(String department) {
        this.department = department;
    }

    public String getFacilityId() {
        return facilityId;
    }

    public void setFacilityId(String facilityId) {
        this.facilityId = facilityId;
    }

    public String getFacilityName() {
        return facilityName;
    }

    public void setFacilityName(String facilityName) {
        this.facilityName = facilityName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getPhone() {
        return phone;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }

    public BigDecimal getConsultationFee() {
        return consultationFee;
    }

    public void setConsultationFee(BigDecimal consultationFee) {
        this.consultationFee = consultationFee;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public java.util.List<TimeSlot> getTimeSlots() {
        return timeSlots;
    }

    public void setTimeSlots(java.util.List<TimeSlot> timeSlots) {
        this.timeSlots = timeSlots;
    }
}
