package com.medicare.appointment.dto;

import com.medicare.appointment.model.Appointment;

public class AppointmentResponse {
    private Appointment appointment;
    private DoctorDto doctor;
    private InvoiceDto invoice;

    public AppointmentResponse() {}

    public AppointmentResponse(Appointment appointment, DoctorDto doctor, InvoiceDto invoice) {
        this.appointment = appointment;
        this.doctor = doctor;
        this.invoice = invoice;
    }

    public Appointment getAppointment() { return appointment; }
    public void setAppointment(Appointment appointment) { this.appointment = appointment; }
    public DoctorDto getDoctor() { return doctor; }
    public void setDoctor(DoctorDto doctor) { this.doctor = doctor; }
    public InvoiceDto getInvoice() { return invoice; }
    public void setInvoice(InvoiceDto invoice) { this.invoice = invoice; }
}
