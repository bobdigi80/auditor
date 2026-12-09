namespace Invoicing.Tests;

public class PaymentTermsTests
{
    [Theory]
    [InlineData("NET14", 14)]
    [InlineData("net30", 30)]
    [InlineData(" NET60 ", 60)]
    public void Net_codes_give_their_days(string code, int days)
    {
        Assert.Equal(new Terms(TermsKind.Net, days), PaymentTerms.Parse(code));
    }

    [Theory]
    [InlineData("NET 30 DAYS")]
    [InlineData("NET")]
    [InlineData("COD")]
    [InlineData("")]
    public void Anything_unreadable_is_net_30(string code)
    {
        Assert.Equal(Terms.Net30, PaymentTerms.Parse(code));
    }

    [Fact]
    public void Net_terms_count_days_from_the_invoice_date()
    {
        var due = PaymentTerms.DueDate(new DateOnly(2026, 6, 20), new Terms(TermsKind.Net, 14));

        Assert.Equal(new DateOnly(2026, 7, 4), due);
    }

    [Theory]
    [InlineData(2026, 3, 15, 2026, 4, 30)]
    [InlineData(2026, 1, 31, 2026, 2, 28)]
    [InlineData(2028, 1, 10, 2028, 2, 29)]
    [InlineData(2026, 8, 1, 2026, 9, 30)]
    public void End_of_month_is_the_last_day_of_the_following_month(
        int year, int month, int day, int dueYear, int dueMonth, int dueDay)
    {
        var due = PaymentTerms.DueDate(new DateOnly(year, month, day), Terms.EndOfFollowingMonth);

        Assert.Equal(new DateOnly(dueYear, dueMonth, dueDay), due);
    }

    [Fact]
    public void An_unpaid_invoice_past_its_due_date_is_overdue()
    {
        var invoice = new Invoice { Number = "INV-1", DueOn = new DateOnly(2026, 5, 1), Status = InvoiceStatus.Issued };

        Assert.True(PaymentTerms.IsOverdue(invoice, new DateOnly(2026, 5, 2)));
        Assert.False(PaymentTerms.IsOverdue(invoice, new DateOnly(2026, 5, 1)));
    }
}
