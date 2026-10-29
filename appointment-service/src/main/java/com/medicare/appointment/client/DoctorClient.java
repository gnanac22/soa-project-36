package com.medicare.appointment.client;

import com.medicare.appointment.dto.DoctorDto;
import com.medicare.appointment.dto.TimeSlotDto;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@FeignClient(name = "doctor-service")
public interface DoctorClient {

    @GetMapping("/doctors/{id}")
    DoctorDto getDoctorById(@PathVariable("id") Long id);

    @PutMapping("/doctors/{id}/slots/{slotId}/book")
    TimeSlotDto bookSlot(
            @PathVariable("id") Long id,
            @PathVariable("slotId") Long slotId,
            @RequestBody Map<String, Long> payload
    );

    @PutMapping("/doctors/{id}/slots/{slotId}/release")
    TimeSlotDto releaseSlot(
            @PathVariable("id") Long id,
            @PathVariable("slotId") Long slotId
    );
}
