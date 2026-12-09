namespace Invoicing;

/// <summary>
/// Takes money off what's owed. See "Payments and credit notes" in README.md.
/// </summary>
public sealed class PaymentService(InvoiceRepository invoices)
{
    public InvoiceStatus RecordPayment(Payment payment)
    {
        var invoice = Payable(payment.InvoiceId, payment.Amount);

        invoice.AmountPaid += payment.Amount;
        invoice.Status = payment.Amount >= invoice.Total ? InvoiceStatus.Paid : InvoiceStatus.PartPaid;

        invoices.SaveReceipt(invoice, "payment", payment.Amount, payment.ReceivedOn, payment.Reference);
        return invoice.Status;
    }

    public InvoiceStatus ApplyCreditNote(CreditNote note)
    {
        var invoice = Payable(note.InvoiceId, note.Amount);

        invoice.AmountPaid += note.Amount;
        invoice.Status = invoice.Balance == 0 ? InvoiceStatus.Paid : InvoiceStatus.PartPaid;

        invoices.SaveReceipt(invoice, "credit", note.Amount, note.IssuedOn, note.Reason);
        return invoice.Status;
    }

    private Invoice Payable(long invoiceId, decimal amount)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(amount);

        var invoice = invoices.Get(invoiceId)
            ?? throw new InvalidOperationException($"Invoice {invoiceId} doesn't exist.");
        if (invoice.Status is not (InvoiceStatus.Issued or InvoiceStatus.PartPaid))
        {
            throw new InvalidOperationException($"Invoice {invoice.Number} is {invoice.Status} and can't take payments.");
        }
        if (amount > invoice.Balance)
        {
            throw new InvalidOperationException(
                $"{amount:0.00} is more than the {invoice.Balance:0.00} still owed on {invoice.Number}.");
        }
        return invoice;
    }
}
