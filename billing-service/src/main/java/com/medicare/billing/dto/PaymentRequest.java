package com.medicare.billing.dto;

public class PaymentRequest {
    private String paymentMethod; // CASH, CREDIT_CARD, INSURANCE, ONLINE
    private String transactionReference;

    public PaymentRequest() {}

    public PaymentRequest(String paymentMethod, String transactionReference) {
        this.paymentMethod = paymentMethod;
        this.transactionReference = transactionReference;
    }

    public String getPaymentMethod() { return paymentMethod; }
    public void setPaymentMethod(String paymentMethod) { this.paymentMethod = paymentMethod; }
    public String getTransactionReference() { return transactionReference; }
    public void setTransactionReference(String transactionReference) { this.transactionReference = transactionReference; }
}
