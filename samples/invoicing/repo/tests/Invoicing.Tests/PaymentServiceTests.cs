namespace Invoicing.Tests;

public sealed class PaymentServiceTests : IDisposable
{
    private static readonly DateOnly IssuedOn = new(2026, 4, 1);

    private readonly TestDatabase _db = new();
    private readonly PaymentService _payments;
    private readonly Invoice _invoice;

    public PaymentServiceTests()
    {
        _payments = new PaymentService(_db.Invoices);
        _invoice = _db.IssueInvoice("NET30", IssuedOn, new InvoiceLine("Drill", 2, 50.00m, VatRate.Standard));
    }

    public void Dispose() => _db.Dispose();

    [Fact]
    public void The_invoice_is_issued_for_its_total()
    {
        var saved = _db.Invoices.Get(_invoice.Id)!;

        Assert.Equal(120.00m, saved.Total);
        Assert.Equal(new DateOnly(2026, 5, 1), saved.DueOn);
        Assert.Equal(InvoiceStatus.Issued, saved.Status);
        Assert.Single(saved.Lines);
    }

    [Fact]
    public void Paying_in_full_marks_it_paid()
    {
        var status = _payments.RecordPayment(new Payment(_invoice.Id, 120.00m, IssuedOn.AddDays(10), "BACS 1182"));

        Assert.Equal(InvoiceStatus.Paid, status);
        Assert.Equal(0m, _db.Invoices.Get(_invoice.Id)!.Balance);
    }

    [Fact]
    public void Paying_part_marks_it_part_paid()
    {
        var status = _payments.RecordPayment(new Payment(_invoice.Id, 50.00m, IssuedOn.AddDays(10), "BACS 1183"));

        Assert.Equal(InvoiceStatus.PartPaid, status);
        Assert.Equal(70.00m, _db.Invoices.Get(_invoice.Id)!.Balance);
    }

    [Fact]
    public void A_credit_note_settling_the_balance_marks_it_paid()
    {
        _payments.RecordPayment(new Payment(_invoice.Id, 100.00m, IssuedOn.AddDays(5), "BACS 1184"));
        var status = _payments.ApplyCreditNote(new CreditNote(_invoice.Id, 20.00m, IssuedOn.AddDays(6), "Damaged case"));

        Assert.Equal(InvoiceStatus.Paid, status);
    }

    [Fact]
    public void Paying_more_than_the_balance_is_refused()
    {
        Assert.Throws<InvalidOperationException>(
            () => _payments.RecordPayment(new Payment(_invoice.Id, 120.01m, IssuedOn, "BACS 1185")));
    }

    [Fact]
    public void A_payment_must_be_more_than_zero()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => _payments.RecordPayment(new Payment(_invoice.Id, 0m, IssuedOn, "BACS 1186")));
    }

    [Fact]
    public void Customers_can_be_found_by_name()
    {
        var found = _db.Customers.FindByName("Harbour");

        Assert.Equal("Harbour Tools Ltd", Assert.Single(found).Name);
    }
}
