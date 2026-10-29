package com.medicare.appointment.dto;

import java.math.BigDecimal;

public class InvoiceCreateRequest {
    private Long appointmentId;
    private Long patientId;
    private String patientName;
    private Long doctorId;
    private String doctorName;
    private String facilityId;
    private BigDecimal consultationFee;
    private BigDecimal facilityCharge;
    private BigDecimal discountAmount;

    public InvoiceCreateRequest() {}

    public InvoiceCreateRequest(Long appointmentId, Long patientId, String patientName, Long doctorId,
                                String doctorName, String facilityId, BigDecimal consultationFee,
                                BigDecimal facilityCharge, BigDecimal discountAmount) {
        this.appointmentId = appointmentId;
        this.patientId = patientId;
        this.patientName = patientName;
        this.doctorId = doctorId;
        this.doctorName = doctorName;
        this.facilityId = facilityId;
        this.consultationFee = consultationFee;
        this.facilityCharge = facilityCharge;
        this.discountAmount = discountAmount;
    }

    public Long getAppointmentId() { return appointmentId; }
    public void setAppointmentId(Long appointmentId) { this.appointmentId = appointmentId; }
    public Long getPatientId() { return patientId; }
    public void setPatientId(Long patientId) { this.patientId = patientId; }
    public String getPatientName() { return patientName; }
    public void setPatientName(String patientName) { this.patientName = patientName; }
    public Long getDoctorId() { return doctorId; }
    public void setDoctorId(Long doctorId) { this.doctorId = doctorId; }
    public String getDoctorName() { return doctorName; }
    public void setDoctorName(String doctorName) { this.doctorName = doctorName; }
    public String getFacilityId() { return facilityId; }
    public void setFacilityId(String facilityId) { this.facilityId = facilityId; }
    public BigDecimal getConsultationFee() { return consultationFee; }
    public void setConsultationFee(BigDecimal consultationFee) { this.consultationFee = consultationFee; }
    public BigDecimal getFacilityCharge() { return facilityCharge; }
    public void setFacilityCharge(BigDecimal facilityCharge) { this.facilityCharge = facilityCharge; }
    public BigDecimal getDiscountAmount() { return discountAmount; }
    public void setDiscountAmount(BigDecimal discountAmount) { this.discountAmount = discountAmount; }
}
