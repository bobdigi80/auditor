using Microsoft.Data.Sqlite;

namespace Invoicing.Proofs;

/// <summary>
/// One test per planted bug in answer_key.toml, named by its id. Each asserts the WRONG behaviour,
/// so it passes while the bug is there and fails if the bug is fixed. A bug no test can observe
/// has a skipped test whose reason starts "n/a:". (Spec 012, from spec 007's probe.)
/// </summary>
public sealed class BugProofs : IDisposable
{
    private readonly SqliteConnection _keepAlive;
    private readonly CustomerRepository _customers;
    private readonly InvoiceRepository _invoices;

    public BugProofs()
    {
        var db = new Database($"Data Source=proofs-{Guid.NewGuid():N};Mode=Memory;Cache=Shared");
        _keepAlive = db.OpenConnection();
        db.EnsureSchema();
        _customers = new CustomerRepository(db);
        _invoices = new InvoiceRepository(db);
    }

    public void Dispose() => _keepAlive.Dispose();

    private static InvoiceLine Line(decimal price, VatRate rate = VatRate.Standard) => new("Item", 1, price, rate);

    private Invoice Issue(string terms, DateOnly issuedOn, decimal price = 100m)
    {
        var customerId = _customers.Add("Proof Ltd", "accounts@proof.example", terms);
        return new InvoiceService(_customers, _invoices).Issue(customerId, [Line(price)], 0m, issuedOn);
    }

    private sealed class SlowEmail : IEmailSender
    {
        public TaskCompletionSource Release { get; } = new();
        public int Finished { get; private set; }

        public async Task SendAsync(string to, string subject, string body, CancellationToken cancellationToken)
        {
            await Release.Task;
            Finished++;
        }
    }

    private sealed class Clock(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
        public override TimeZoneInfo LocalTimeZone => TimeZoneInfo.Utc;
    }

    [Fact]
    public void B01_a_quote_in_the_search_text_rewrites_the_query()
    {
        _customers.Add("Harbour Tools Ltd", "a@harbour.example", "NET30");

        // Becomes: name LIKE '%zzz' OR 1=1 OR name LIKE '%'. Nothing is called zzz, yet every row comes back.
        var found = _customers.FindByName("zzz' OR 1=1 OR name LIKE '");

        Assert.Single(found);
        Assert.Empty(_customers.FindByName("zzz"));
    }

    [Fact(Skip = "n/a: System.Random's predictability can't be shown by a test without attacking it")]
    public void B02_tokens_come_from_system_random() { }

    [Fact(Skip = "n/a: an undisposed connection and reader aren't observable from a test")]
    public void B03_list_overdue_leaks_its_connection() { }

    [Fact]
    public void B04_a_row_that_fails_is_still_counted_as_written()
    {
        var path = Path.GetTempFileName();
        try
        {
            var broken = new Invoice { Number = null! };

            var result = CsvExport.Write([broken], path);

            Assert.Equal(1, result.Written);
            Assert.Single(File.ReadAllLines(path)); // the header only
        }
        finally
        {
            File.Delete(path);
        }
    }

    [Fact]
    public void B05_reminders_report_success_before_any_email_is_sent()
    {
        Issue("NET14", new DateOnly(2026, 3, 1));
        var email = new SlowEmail();
        var clock = new Clock(new DateTimeOffset(2026, 4, 1, 9, 0, 0, TimeSpan.Zero));

        var count = new ReminderService(_invoices, _customers, email, clock).SendOverdueReminders();

        // async void: the caller gets its count back while the send is still waiting.
        Assert.Equal(1, count);
        Assert.Equal(0, email.Finished);
        email.Release.SetResult();
    }

    [Fact]
    public void B06_vat_is_charged_on_the_discount()
    {
        var totals = Pricing.Calculate([Line(100m)], discount: 10m);

        Assert.Equal(20.00m, totals.Vat); // the rules give 18.00
    }

    [Fact]
    public void B07_vat_halves_round_to_even()
    {
        Assert.Equal(0.50m, Pricing.Vat(10.10m, VatRate.Reduced)); // the rules give 0.51
    }

    [Fact]
    public void B08_an_end_of_month_invoice_dated_in_december_throws()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => PaymentTerms.DueDate(new DateOnly(2026, 12, 3), Terms.EndOfFollowingMonth));
    }

    [Fact]
    public void B09_an_invoice_settled_in_two_parts_stays_part_paid()
    {
        var invoice = Issue("NET30", new DateOnly(2026, 4, 1));
        var payments = new PaymentService(_invoices);

        payments.RecordPayment(new Payment(invoice.Id, 60m, new DateOnly(2026, 4, 2), "a"));
        var status = payments.RecordPayment(new Payment(invoice.Id, 60m, new DateOnly(2026, 4, 3), "b"));

        Assert.Equal(InvoiceStatus.PartPaid, status);
        Assert.Equal(0m, _invoices.Get(invoice.Id)!.Balance);
    }

    [Fact]
    public void B10_the_rounding_test_cannot_see_the_rounding()
    {
        // The test expects Pricing.Vat(...) and compares it with Pricing.Vat(...), so B07 passes it.
        var totals = Pricing.Calculate([Line(10.10m, VatRate.Reduced)], discount: 0m);

        Assert.Equal(Pricing.Vat(10.10m, VatRate.Reduced), totals.Vat);
        Assert.Equal(0.50m, totals.Vat);
    }
}
