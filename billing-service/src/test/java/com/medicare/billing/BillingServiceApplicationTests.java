package com.medicare.billing;

import com.medicare.billing.dto.InvoiceCreateRequest;
import com.medicare.billing.dto.PaymentRequest;
import com.medicare.billing.model.ConsultationInvoice;
import com.medicare.billing.model.InvoiceStatus;
import com.medicare.billing.service.BillingService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class BillingServiceApplicationTests {

    @Autowired
    private BillingService billingService;

    @Test
    void testInvoiceGenerationAndPayment() {
        InvoiceCreateRequest req = new InvoiceCreateRequest();
        req.setAppointmentId(200L);
        req.setPatientId(10L);
        req.setPatientName("Jane Patient");
        req.setDoctorId(2L);
        req.setDoctorName("Dr. House");
        req.setFacilityId("FAC-WEST");
        req.setConsultationFee(new BigDecimal("150.00"));
        req.setFacilityCharge(new BigDecimal("25.00"));
        req.setDiscountAmount(BigDecimal.ZERO);

        ConsultationInvoice invoice = billingService.generateInvoice(req);
        assertNotNull(invoice.getId());
        assertEquals(InvoiceStatus.UNPAID, invoice.getStatus());

        // subtotal = 175.00, tax 5% = 8.75, total = 183.75
        assertEquals(new BigDecimal("175.00"), invoice.getSubtotal());
        assertEquals(new BigDecimal("8.75"), invoice.getTaxAmount());
        assertEquals(new BigDecimal("183.75"), invoice.getTotalPayable());

        // Process payment
        PaymentRequest payReq = new PaymentRequest("CREDIT_CARD", "TXN-998877");
        ConsultationInvoice paid = billingService.processPayment(invoice.getId(), payReq);
        assertEquals(InvoiceStatus.PAID, paid.getStatus());
        assertEquals("CREDIT_CARD", paid.getPaymentMethod());
        assertNotNull(paid.getPaidAt());
    }
}
