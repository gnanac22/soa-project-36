package com.medicare.appointment.client;

import com.medicare.appointment.dto.InvoiceCreateRequest;
import com.medicare.appointment.dto.InvoiceDto;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@FeignClient(name = "billing-service")
public interface BillingClient {

    @PostMapping("/billing/invoices")
    InvoiceDto createInvoice(@RequestBody InvoiceCreateRequest request);

    @GetMapping("/billing/invoices/{id}")
    InvoiceDto getInvoiceById(@PathVariable("id") Long id);
}
