using Microsoft.Data.Sqlite;

namespace Invoicing.Tests;

/// <summary>
/// A private in-memory database for one test. SQLite drops a shared in-memory database when its
/// last connection closes, so one connection stays open for the test's lifetime.
/// </summary>
public sealed class TestDatabase : IDisposable
{
    private readonly SqliteConnection _keepAlive;

    public TestDatabase()
    {
        var name = $"invoicing-{Guid.NewGuid():N}";
        Db = new Database($"Data Source={name};Mode=Memory;Cache=Shared");
        _keepAlive = Db.OpenConnection();
        Db.EnsureSchema();
        Customers = new CustomerRepository(Db);
        Invoices = new InvoiceRepository(Db);
    }

    public Database Db { get; }
    public CustomerRepository Customers { get; }
    public InvoiceRepository Invoices { get; }

    public Invoice IssueInvoice(string termsCode, DateOnly issuedOn, params InvoiceLine[] lines)
    {
        var customerId = Customers.Add("Harbour Tools Ltd", "accounts@harbour.example", termsCode);
        return new InvoiceService(Customers, Invoices).Issue(customerId, lines, 0m, issuedOn);
    }

    public void Dispose() => _keepAlive.Dispose();
}
