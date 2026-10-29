package com.medicare.billing.service;

import com.medicare.billing.dto.InvoiceCreateRequest;
import com.medicare.billing.dto.PaymentRequest;
import com.medicare.billing.model.ConsultationInvoice;
import com.medicare.billing.model.InvoiceStatus;
import com.medicare.billing.repository.InvoiceRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.List;

@Service
public class BillingService {

    private final InvoiceRepository invoiceRepository;
    private static final BigDecimal DEFAULT_TAX_RATE = new BigDecimal("0.05"); // 5% VAT/Tax

    public BillingService(InvoiceRepository invoiceRepository) {
        this.invoiceRepository = invoiceRepository;
    }

    @Transactional
    public ConsultationInvoice generateInvoice(InvoiceCreateRequest request) {
        // Check if invoice already exists for this appointment
        return invoiceRepository.findByAppointmentId(request.getAppointmentId())
                .orElseGet(() -> {
                    ConsultationInvoice invoice = new ConsultationInvoice();
                    invoice.setAppointmentId(request.getAppointmentId());
                    invoice.setPatientId(request.getPatientId());
                    invoice.setPatientName(request.getPatientName());
                    invoice.setDoctorId(request.getDoctorId());
                    invoice.setDoctorName(request.getDoctorName());
                    invoice.setFacilityId(request.getFacilityId());

                    BigDecimal fee = request.getConsultationFee() != null ? request.getConsultationFee() : BigDecimal.ZERO;
                    BigDecimal facilityCharge = request.getFacilityCharge() != null ? request.getFacilityCharge() : new BigDecimal("25.00");
                    BigDecimal discount = request.getDiscountAmount() != null ? request.getDiscountAmount() : BigDecimal.ZERO;

                    BigDecimal subtotal = fee.add(facilityCharge).subtract(discount);
                    if (subtotal.compareTo(BigDecimal.ZERO) < 0) {
                        subtotal = BigDecimal.ZERO;
                    }

                    BigDecimal taxAmount = subtotal.multiply(DEFAULT_TAX_RATE).setScale(2, RoundingMode.HALF_UP);
                    BigDecimal totalPayable = subtotal.add(taxAmount).setScale(2, RoundingMode.HALF_UP);

                    invoice.setConsultationFee(fee);
                    invoice.setFacilityCharge(facilityCharge);
                    invoice.setDiscountAmount(discount);
                    invoice.setSubtotal(subtotal);
                    invoice.setTaxRate(DEFAULT_TAX_RATE);
                    invoice.setTaxAmount(taxAmount);
                    invoice.setTotalPayable(totalPayable);
                    invoice.setStatus(InvoiceStatus.UNPAID);
                    invoice.setIssuedAt(LocalDateTime.now());

                    return invoiceRepository.save(invoice);
                });
    }

    public ConsultationInvoice getInvoiceById(Long id) {
        return invoiceRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Invoice not found with ID: " + id));
    }

    public ConsultationInvoice getInvoiceByAppointmentId(Long appointmentId) {
        return invoiceRepository.findByAppointmentId(appointmentId)
                .orElseThrow(() -> new IllegalArgumentException("Invoice not found for Appointment ID: " + appointmentId));
    }

    public List<ConsultationInvoice> getInvoices(Long patientId, InvoiceStatus status) {
        if (patientId != null) {
            return invoiceRepository.findByPatientId(patientId);
        } else if (status != null) {
            return invoiceRepository.findByStatus(status);
        }
        return invoiceRepository.findAll();
    }

    @Transactional
    public ConsultationInvoice processPayment(Long invoiceId, PaymentRequest payment) {
        ConsultationInvoice invoice = getInvoiceById(invoiceId);

        if (invoice.getStatus() == InvoiceStatus.PAID) {
            return invoice; // Idempotent
        }

        if (invoice.getStatus() == InvoiceStatus.CANCELLED) {
            throw new IllegalStateException("Cannot pay a cancelled invoice");
        }

        invoice.setStatus(InvoiceStatus.PAID);
        invoice.setPaymentMethod(payment != null && payment.getPaymentMethod() != null ? payment.getPaymentMethod() : "ONLINE");
        invoice.setPaidAt(LocalDateTime.now());

        return invoiceRepository.save(invoice);
    }
}
