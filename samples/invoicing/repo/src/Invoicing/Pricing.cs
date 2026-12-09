namespace Invoicing;

/// <summary>
/// Works out what an invoice costs. See "Billing rules" in README.md.
/// </summary>
public static class Pricing
{
    public static decimal RateOf(VatRate rate) => rate switch
    {
        VatRate.Standard => 0.20m,
        VatRate.Reduced => 0.05m,
        VatRate.Zero => 0m,
        _ => throw new ArgumentOutOfRangeException(nameof(rate)),
    };

    public static decimal LineNet(InvoiceLine line)
    {
        if (line.Quantity < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(line), "Quantity must be at least 1.");
        }
        if (line.UnitPrice < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(line), "Unit price can't be negative.");
        }
        return line.Quantity * line.UnitPrice;
    }

    public static decimal Vat(decimal net, VatRate rate) => Math.Round(net * RateOf(rate), 2);

    public static InvoiceTotals Calculate(IReadOnlyCollection<InvoiceLine> lines, decimal discount)
    {
        if (lines.Count == 0)
        {
            throw new ArgumentException("An invoice needs at least one line.", nameof(lines));
        }
        ArgumentOutOfRangeException.ThrowIfNegative(discount);

        var netByRate = lines
            .GroupBy(line => line.Rate)
            .ToDictionary(group => group.Key, group => group.Sum(LineNet));

        var standardNet = netByRate.GetValueOrDefault(VatRate.Standard);
        if (discount > standardNet)
        {
            throw new InvalidOperationException(
                $"The discount ({discount:0.00}) is more than the standard-rated net ({standardNet:0.00}).");
        }

        var vat = netByRate.Sum(pair => Vat(pair.Value, pair.Key));
        var net = netByRate.Values.Sum() - discount;
        return new InvoiceTotals(net, vat, net + vat);
    }
}
