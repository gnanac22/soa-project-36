package com.medicare.billing.repository;

import com.medicare.billing.model.ConsultationInvoice;
import com.medicare.billing.model.InvoiceStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface InvoiceRepository extends JpaRepository<ConsultationInvoice, Long> {
    Optional<ConsultationInvoice> findByAppointmentId(Long appointmentId);
    List<ConsultationInvoice> findByPatientId(Long patientId);
    List<ConsultationInvoice> findByStatus(InvoiceStatus status);
}
