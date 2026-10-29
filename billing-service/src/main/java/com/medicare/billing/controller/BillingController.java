package com.medicare.billing.controller;

import com.medicare.billing.dto.InvoiceCreateRequest;
import com.medicare.billing.dto.PaymentRequest;
import com.medicare.billing.model.ConsultationInvoice;
import com.medicare.billing.model.InvoiceStatus;
import com.medicare.billing.service.BillingService;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/billing")
public class BillingController {

    private final BillingService billingService;

    public BillingController(BillingService billingService) {
        this.billingService = billingService;
    }

    @PostMapping("/invoices")
    public ResponseEntity<ConsultationInvoice> createInvoice(@RequestBody InvoiceCreateRequest request) {
        ConsultationInvoice invoice = billingService.generateInvoice(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(invoice);
    }

    @GetMapping("/invoices")
    public ResponseEntity<List<ConsultationInvoice>> getInvoices(
            @RequestParam(required = false) Long patientId,
            @RequestParam(required = false) InvoiceStatus status) {
        return ResponseEntity.ok(billingService.getInvoices(patientId, status));
    }

    @GetMapping("/invoices/{id}")
    public ResponseEntity<?> getInvoiceById(@PathVariable Long id) {
        try {
            return ResponseEntity.ok(billingService.getInvoiceById(id));
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("error", e.getMessage()));
        }
    }

    @GetMapping("/invoices/appointment/{appointmentId}")
    public ResponseEntity<?> getInvoiceByAppointmentId(@PathVariable Long appointmentId) {
        try {
            return ResponseEntity.ok(billingService.getInvoiceByAppointmentId(appointmentId));
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("error", e.getMessage()));
        }
    }

    @PostMapping("/invoices/{id}/pay")
    public ResponseEntity<?> payInvoice(
            @PathVariable Long id,
            @RequestBody(required = false) PaymentRequest payment) {
        try {
            ConsultationInvoice paid = billingService.processPayment(id, payment);
            return ResponseEntity.ok(paid);
        } catch (IllegalStateException e) {
            return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(Map.of("error", e.getMessage()));
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("error", e.getMessage()));
        }
    }

    @GetMapping("/health")
    public ResponseEntity<Map<String, String>> health() {
        return ResponseEntity.ok(Map.of("status", "UP", "service", "billing-service"));
    }
}
