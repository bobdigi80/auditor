namespace Invoicing;

public enum InvoiceStatus
{
    Draft,
    Issued,
    PartPaid,
    Paid,
    Void,
}

public enum VatRate
{
    Standard,
    Reduced,
    Zero,
}

public enum TermsKind
{
    Net,
    EndOfMonth,
}

public sealed record Terms(TermsKind Kind, int Days)
{
    public static readonly Terms Net30 = new(TermsKind.Net, 30);
    public static readonly Terms EndOfFollowingMonth = new(TermsKind.EndOfMonth, 0);
}

public sealed record Customer(long Id, string Name, string Email, string TermsCode);

public sealed record InvoiceLine(string Description, int Quantity, decimal UnitPrice, VatRate Rate);

public sealed record InvoiceTotals(decimal Net, decimal Vat, decimal Total);

public sealed class Invoice
{
    public long Id { get; set; }
    public required string Number { get; init; }
    public long CustomerId { get; init; }
    public DateOnly IssuedOn { get; init; }
    public DateOnly DueOn { get; init; }
    public decimal Discount { get; init; }
    public List<InvoiceLine> Lines { get; init; } = [];
    public decimal Net { get; init; }
    public decimal Vat { get; init; }
    public decimal Total { get; init; }
    public decimal AmountPaid { get; set; }
    public InvoiceStatus Status { get; set; } = InvoiceStatus.Draft;

    public decimal Balance => Total - AmountPaid;
}

public sealed record Payment(long InvoiceId, decimal Amount, DateOnly ReceivedOn, string Reference);

public sealed record CreditNote(long InvoiceId, decimal Amount, DateOnly IssuedOn, string Reason);
