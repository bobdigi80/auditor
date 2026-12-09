using System.Globalization;

namespace Invoicing;

/// <summary>
/// Turns a customer's terms code into a due date. See "Payment terms" in README.md.
/// </summary>
public static class PaymentTerms
{
    public static Terms Parse(string code)
    {
        var trimmed = code.Trim();
        if (trimmed.Equals("EOM", StringComparison.OrdinalIgnoreCase))
        {
            return Terms.EndOfFollowingMonth;
        }
        if (!trimmed.StartsWith("NET", StringComparison.OrdinalIgnoreCase))
        {
            return Terms.Net30;
        }

        try
        {
            var days = int.Parse(trimmed.AsSpan(3), NumberStyles.None, CultureInfo.InvariantCulture);
            return new Terms(TermsKind.Net, days);
        }
        catch (FormatException)
        {
            // Records imported from the old system have codes like "NET" or "NET 30 DAYS".
            return Terms.Net30;
        }
    }

    public static DateOnly DueDate(DateOnly issuedOn, Terms terms) => terms.Kind switch
    {
        TermsKind.Net => issuedOn.AddDays(terms.Days),
        TermsKind.EndOfMonth => EndOfFollowingMonth(issuedOn),
        _ => throw new ArgumentOutOfRangeException(nameof(terms)),
    };

    public static bool IsOverdue(Invoice invoice, DateOnly today) =>
        invoice.Status is InvoiceStatus.Issued or InvoiceStatus.PartPaid && invoice.DueOn < today;

    private static DateOnly EndOfFollowingMonth(DateOnly issuedOn)
    {
        var startOfNextMonth = new DateOnly(issuedOn.Year, issuedOn.Month + 1, 1);
        return startOfNextMonth.AddMonths(1).AddDays(-1);
    }
}
