using Microsoft.Data.Sqlite;

namespace Invoicing;

public sealed class Database(string connectionString)
{
    private const string Schema = """
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            terms_code TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY,
            number TEXT NOT NULL UNIQUE,
            customer_id INTEGER NOT NULL REFERENCES customers (id),
            issued_on TEXT NOT NULL,
            due_on TEXT NOT NULL,
            discount TEXT NOT NULL,
            net TEXT NOT NULL,
            vat TEXT NOT NULL,
            total TEXT NOT NULL,
            amount_paid TEXT NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS invoice_lines (
            invoice_id INTEGER NOT NULL REFERENCES invoices (id),
            position INTEGER NOT NULL,
            description TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price TEXT NOT NULL,
            rate TEXT NOT NULL,
            PRIMARY KEY (invoice_id, position)
        );
        CREATE TABLE IF NOT EXISTS receipts (
            id INTEGER PRIMARY KEY,
            invoice_id INTEGER NOT NULL REFERENCES invoices (id),
            kind TEXT NOT NULL,
            amount TEXT NOT NULL,
            received_on TEXT NOT NULL,
            reference TEXT NOT NULL
        );
        """;

    /// <summary>
    /// Opens a new connection. The caller owns it and must dispose it.
    /// </summary>
    public SqliteConnection OpenConnection()
    {
        var connection = new SqliteConnection(connectionString);
        connection.Open();
        return connection;
    }

    public void EnsureSchema()
    {
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = Schema;
        command.ExecuteNonQuery();
    }
}
