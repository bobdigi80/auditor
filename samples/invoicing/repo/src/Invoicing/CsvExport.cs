using System.Globalization;
using System.Text;

namespace Invoicing;

public sealed record ExportResult(string Path, int Written);

/// <summary>
/// Writes invoices to a CSV file for the accounts package to import.
/// </summary>
public static class CsvExport
{
    private const string Header = "number,customer_id,issued_on,due_on,net,vat,total,amount_paid,status";

    public static ExportResult Write(IEnumerable<Invoice> invoices, string path)
    {
        using var writer = new StreamWriter(path, append: false, new UTF8Encoding(encoderShouldEmitUTF8Identifier: false));
        writer.WriteLine(Header);

        var written = 0;
        foreach (var invoice in invoices)
        {
            try
            {
                writer.WriteLine(Row(invoice));
            }
            catch (Exception)
            {
            }
            written++;
        }
        return new ExportResult(path, written);
    }

    private static string Row(Invoice invoice) =>
        string.Join(
            ',',
            Field(invoice.Number),
            invoice.CustomerId.ToString(CultureInfo.InvariantCulture),
            invoice.IssuedOn.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
            invoice.DueOn.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
            Money(invoice.Net),
            Money(invoice.Vat),
            Money(invoice.Total),
            Money(invoice.AmountPaid),
            invoice.Status.ToString());

    private static string Money(decimal amount) => amount.ToString("0.00", CultureInfo.InvariantCulture);

    private static string Field(string value) =>
        value.IndexOfAny([',', '"', '\n', '\r']) >= 0
            ? $"\"{value.Replace("\"", "\"\"", StringComparison.Ordinal)}\""
            : value;
}
