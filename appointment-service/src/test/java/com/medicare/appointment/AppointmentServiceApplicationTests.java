package com.medicare.appointment;

import com.medicare.appointment.client.BillingClient;
import com.medicare.appointment.client.DoctorClient;
import com.medicare.appointment.dto.DoctorDto;
import com.medicare.appointment.dto.InvoiceDto;
import com.medicare.appointment.dto.TimeSlotDto;
import com.medicare.appointment.dto.AppointmentRequest;
import com.medicare.appointment.model.Appointment;
import com.medicare.appointment.model.AppointmentStatus;
import com.medicare.appointment.service.AppointmentService;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;

@SpringBootTest
class AppointmentServiceApplicationTests {

    @Autowired
    private AppointmentService appointmentService;

    @MockBean
    private DoctorClient doctorClient;

    @MockBean
    private BillingClient billingClient;

    @Test
    void testAppointmentBookingAndCompletionFlow() {
        // Setup doctor mock
        DoctorDto doctor = new DoctorDto();
        doctor.setId(1L);
        doctor.setName("Dr. Sarah Palmer");
        doctor.setFacilityId("FAC-001");
        doctor.setFacilityName("MediCare Central");
        doctor.setConsultationFee(new BigDecimal("150.00"));

        Mockito.when(doctorClient.getDoctorById(1L)).thenReturn(doctor);

        TimeSlotDto slotDto = new TimeSlotDto();
        slotDto.setId(10L);
        slotDto.setStatus("BOOKED");
        Mockito.when(doctorClient.bookSlot(eq(1L), eq(10L), any())).thenReturn(slotDto);

        InvoiceDto invoiceDto = new InvoiceDto();
        invoiceDto.setId(500L);
        invoiceDto.setTotalPayable(new BigDecimal("183.75"));
        invoiceDto.setStatus("UNPAID");
        Mockito.when(billingClient.createInvoice(any())).thenReturn(invoiceDto);

        // Book appointment
        AppointmentRequest req = new AppointmentRequest();
        req.setPatientId(99L);
        req.setPatientName("John Doe");
        req.setPatientEmail("john.doe@example.com");
        req.setDoctorId(1L);
        req.setSlotId(10L);
        req.setAppointmentDate(LocalDate.now().plusDays(2));
        req.setStartTime(LocalTime.of(14, 0));
        req.setEndTime(LocalTime.of(14, 30));
        req.setReasonForVisit("Annual Heart Checkup");

        Appointment booked = appointmentService.bookAppointment(req);
        assertNotNull(booked.getId());
        assertEquals(AppointmentStatus.CONFIRMED, booked.getStatus());
        assertEquals("Dr. Sarah Palmer", booked.getDoctorName());

        // Complete appointment -> triggers billing
        Appointment completed = appointmentService.completeAppointment(booked.getId());
        assertEquals(AppointmentStatus.COMPLETED, completed.getStatus());
        assertEquals(500L, completed.getInvoiceId());
    }
}
