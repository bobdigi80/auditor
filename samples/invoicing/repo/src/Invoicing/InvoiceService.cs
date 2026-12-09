using System.Globalization;

namespace Invoicing;

/// <summary>
/// Raises invoices: prices them, sets the due date from the customer's terms, and numbers them.
/// </summary>
public sealed class InvoiceService(CustomerRepository customers, InvoiceRepository invoices)
{
    public Invoice Issue(long customerId, IReadOnlyCollection<InvoiceLine> lines, decimal discount, DateOnly issuedOn)
    {
        var customer = customers.Get(customerId)
            ?? throw new InvalidOperationException($"Customer {customerId} doesn't exist.");

        var totals = Pricing.Calculate(lines, discount);
        var terms = PaymentTerms.Parse(customer.TermsCode);

        var invoice = new Invoice
        {
            Number = NextNumber(issuedOn),
            CustomerId = customer.Id,
            IssuedOn = issuedOn,
            DueOn = PaymentTerms.DueDate(issuedOn, terms),
            Discount = discount,
            Lines = [.. lines],
            Net = totals.Net,
            Vat = totals.Vat,
            Total = totals.Total,
            Status = InvoiceStatus.Issued,
        };
        invoices.Add(invoice);
        return invoice;
    }

    private static string NextNumber(DateOnly issuedOn) =>
        string.Create(
            CultureInfo.InvariantCulture,
            $"INV-{issuedOn:yyyyMM}-{Guid.NewGuid().ToString("N")[..6].ToUpperInvariant()}");
}
