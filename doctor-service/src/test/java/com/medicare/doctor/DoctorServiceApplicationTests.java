package com.medicare.doctor;

import com.medicare.doctor.dto.DoctorRequest;
import com.medicare.doctor.dto.TimeSlotRequest;
import com.medicare.doctor.model.Doctor;
import com.medicare.doctor.model.SlotStatus;
import com.medicare.doctor.model.TimeSlot;
import com.medicare.doctor.service.DoctorService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class DoctorServiceApplicationTests {

    @Autowired
    private DoctorService doctorService;

    @Test
    void testDoctorProfileAndSlotManagement() {
        DoctorRequest docReq = new DoctorRequest();
        docReq.setName("Dr. Sarah Palmer");
        docReq.setSpecialization("Cardiology");
        docReq.setDepartment("Cardiovascular Medicine");
        docReq.setFacilityId("FAC-001");
        docReq.setFacilityName("MediCare Central Hospital");
        docReq.setEmail("sarah.palmer@medicare.com");
        docReq.setPhone("+1-555-0199");
        docReq.setConsultationFee(new BigDecimal("150.00"));

        Doctor createdDoc = doctorService.createDoctor(docReq);
        assertNotNull(createdDoc.getId());
        assertEquals("Dr. Sarah Palmer", createdDoc.getName());

        TimeSlotRequest slotReq = new TimeSlotRequest();
        slotReq.setSlotDate(LocalDate.now().plusDays(1));
        slotReq.setStartTime(LocalTime.of(10, 0));
        slotReq.setEndTime(LocalTime.of(10, 30));

        TimeSlot slot = doctorService.addTimeSlot(createdDoc.getId(), slotReq);
        assertNotNull(slot.getId());
        assertEquals(SlotStatus.AVAILABLE, slot.getStatus());

        // Book slot
        TimeSlot booked = doctorService.bookTimeSlot(createdDoc.getId(), slot.getId(), 101L);
        assertEquals(SlotStatus.BOOKED, booked.getStatus());
        assertEquals(101L, booked.getBookedAppointmentId());

        // Attempting to book again throws exception (conflict elimination)
        assertThrows(IllegalStateException.class, () ->
                doctorService.bookTimeSlot(createdDoc.getId(), slot.getId(), 102L));

        // Release slot
        TimeSlot released = doctorService.releaseTimeSlot(createdDoc.getId(), slot.getId());
        assertEquals(SlotStatus.AVAILABLE, released.getStatus());
    }
}
