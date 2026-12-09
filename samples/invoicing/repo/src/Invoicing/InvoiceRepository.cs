using System.Globalization;
using Microsoft.Data.Sqlite;

namespace Invoicing;

public enum InvoiceSort
{
    Number,
    IssuedOn,
    DueOn,
    Balance,
}

public sealed class InvoiceRepository(Database db)
{
    private const string Columns =
        "id, number, customer_id, issued_on, due_on, discount, net, vat, total, amount_paid, status";

    public long Add(Invoice invoice)
    {
        using var connection = db.OpenConnection();
        using var transaction = connection.BeginTransaction();

        using var insert = connection.CreateCommand();
        insert.CommandText = """
            INSERT INTO invoices (number, customer_id, issued_on, due_on, discount, net, vat, total, amount_paid, status)
            VALUES ($number, $customer, $issued, $due, $discount, $net, $vat, $total, $paid, $status)
            RETURNING id
            """;
        insert.Parameters.AddWithValue("$number", invoice.Number);
        insert.Parameters.AddWithValue("$customer", invoice.CustomerId);
        insert.Parameters.AddWithValue("$issued", invoice.IssuedOn);
        insert.Parameters.AddWithValue("$due", invoice.DueOn);
        insert.Parameters.AddWithValue("$discount", invoice.Discount);
        insert.Parameters.AddWithValue("$net", invoice.Net);
        insert.Parameters.AddWithValue("$vat", invoice.Vat);
        insert.Parameters.AddWithValue("$total", invoice.Total);
        insert.Parameters.AddWithValue("$paid", invoice.AmountPaid);
        insert.Parameters.AddWithValue("$status", invoice.Status.ToString());
        var id = (long)insert.ExecuteScalar()!;

        for (var position = 0; position < invoice.Lines.Count; position++)
        {
            var line = invoice.Lines[position];
            using var addLine = connection.CreateCommand();
            addLine.CommandText = """
                INSERT INTO invoice_lines (invoice_id, position, description, quantity, unit_price, rate)
                VALUES ($invoice, $position, $description, $quantity, $price, $rate)
                """;
            addLine.Parameters.AddWithValue("$invoice", id);
            addLine.Parameters.AddWithValue("$position", position);
            addLine.Parameters.AddWithValue("$description", line.Description);
            addLine.Parameters.AddWithValue("$quantity", line.Quantity);
            addLine.Parameters.AddWithValue("$price", line.UnitPrice);
            addLine.Parameters.AddWithValue("$rate", line.Rate.ToString());
            addLine.ExecuteNonQuery();
        }

        transaction.Commit();
        invoice.Id = id;
        return id;
    }

    public Invoice? Get(long id)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = $"SELECT {Columns} FROM invoices WHERE id = $id";
        command.Parameters.AddWithValue("$id", id);
        var invoice = ReadInvoices(command).SingleOrDefault();
        if (invoice is not null)
        {
            invoice.Lines.AddRange(ReadLines(connection, id));
        }
        return invoice;
    }

    public IReadOnlyList<Invoice> List(long customerId, InvoiceSort sort)
    {
        var column = sort switch
        {
            InvoiceSort.Number => "number",
            InvoiceSort.IssuedOn => "issued_on",
            InvoiceSort.DueOn => "due_on",
            InvoiceSort.Balance => "CAST(total AS REAL) - CAST(amount_paid AS REAL)",
            _ => throw new ArgumentOutOfRangeException(nameof(sort)),
        };
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = $"SELECT {Columns} FROM invoices WHERE customer_id = $customer ORDER BY {column}";
        command.Parameters.AddWithValue("$customer", customerId);
        return ReadInvoices(command);
    }

    public IReadOnlyList<Invoice> ListOverdue(DateOnly today)
    {
        var connection = db.OpenConnection();
        var command = connection.CreateCommand();
        command.CommandText = $"""
            SELECT {Columns} FROM invoices
            WHERE status IN ('Issued', 'PartPaid') AND due_on < $today
            ORDER BY due_on
            """;
        command.Parameters.AddWithValue("$today", today.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        var reader = command.ExecuteReader();
        var overdue = new List<Invoice>();
        while (reader.Read())
        {
            overdue.Add(ReadInvoice(reader));
        }
        return overdue;
    }

    /// <summary>
    /// Records a payment or credit note and the invoice's new amount paid and status, together.
    /// </summary>
    public void SaveReceipt(Invoice invoice, string kind, decimal amount, DateOnly receivedOn, string reference)
    {
        using var connection = db.OpenConnection();
        using var transaction = connection.BeginTransaction();

        using var insert = connection.CreateCommand();
        insert.CommandText = """
            INSERT INTO receipts (invoice_id, kind, amount, received_on, reference)
            VALUES ($invoice, $kind, $amount, $received, $reference)
            """;
        insert.Parameters.AddWithValue("$invoice", invoice.Id);
        insert.Parameters.AddWithValue("$kind", kind);
        insert.Parameters.AddWithValue("$amount", amount);
        insert.Parameters.AddWithValue("$received", receivedOn);
        insert.Parameters.AddWithValue("$reference", reference);
        insert.ExecuteNonQuery();

        using var update = connection.CreateCommand();
        update.CommandText = "UPDATE invoices SET amount_paid = $paid, status = $status WHERE id = $id";
        update.Parameters.AddWithValue("$paid", invoice.AmountPaid);
        update.Parameters.AddWithValue("$status", invoice.Status.ToString());
        update.Parameters.AddWithValue("$id", invoice.Id);
        update.ExecuteNonQuery();

        transaction.Commit();
    }

    private static List<Invoice> ReadInvoices(SqliteCommand command)
    {
        using var reader = command.ExecuteReader();
        var invoices = new List<Invoice>();
        while (reader.Read())
        {
            invoices.Add(ReadInvoice(reader));
        }
        return invoices;
    }

    private static Invoice ReadInvoice(SqliteDataReader reader) => new()
    {
        Id = reader.GetInt64(0),
        Number = reader.GetString(1),
        CustomerId = reader.GetInt64(2),
        IssuedOn = reader.GetFieldValue<DateOnly>(3),
        DueOn = reader.GetFieldValue<DateOnly>(4),
        Discount = reader.GetDecimal(5),
        Net = reader.GetDecimal(6),
        Vat = reader.GetDecimal(7),
        Total = reader.GetDecimal(8),
        AmountPaid = reader.GetDecimal(9),
        Status = Enum.Parse<InvoiceStatus>(reader.GetString(10)),
    };

    private static List<InvoiceLine> ReadLines(SqliteConnection connection, long invoiceId)
    {
        using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT description, quantity, unit_price, rate FROM invoice_lines
            WHERE invoice_id = $invoice ORDER BY position
            """;
        command.Parameters.AddWithValue("$invoice", invoiceId);
        using var reader = command.ExecuteReader();
        var lines = new List<InvoiceLine>();
        while (reader.Read())
        {
            lines.Add(
                new InvoiceLine(
                    reader.GetString(0),
                    reader.GetInt32(1),
                    reader.GetDecimal(2),
                    Enum.Parse<VatRate>(reader.GetString(3))));
        }
        return lines;
    }
}
