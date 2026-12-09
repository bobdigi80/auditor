namespace Invoicing.Tests;

public class PricingTests
{
    private static InvoiceLine Line(int quantity, decimal price, VatRate rate = VatRate.Standard) =>
        new("Item", quantity, price, rate);

    [Fact]
    public void Standard_rate_adds_twenty_percent()
    {
        var totals = Pricing.Calculate([Line(2, 12.50m)], discount: 0m);

        Assert.Equal(new InvoiceTotals(25.00m, 5.00m, 30.00m), totals);
    }

    [Fact]
    public void Each_rate_is_totalled_separately()
    {
        var totals = Pricing.Calculate(
            [Line(1, 40.00m), Line(4, 2.50m, VatRate.Reduced), Line(1, 9.99m, VatRate.Zero)],
            discount: 0m);

        Assert.Equal(59.99m, totals.Net);
        Assert.Equal(8.50m, totals.Vat);
        Assert.Equal(68.49m, totals.Total);
    }

    [Fact]
    public void Reduced_rate_vat_is_rounded_to_the_penny()
    {
        var totals = Pricing.Calculate([Line(3, 4.35m, VatRate.Reduced)], discount: 0m);

        Assert.Equal(Pricing.Vat(13.05m, VatRate.Reduced), totals.Vat);
    }

    [Fact]
    public void A_discount_comes_off_the_net()
    {
        var totals = Pricing.Calculate([Line(1, 100.00m)], discount: 10.00m);

        Assert.Equal(90.00m, totals.Net);
    }

    [Fact]
    public void A_discount_cannot_be_more_than_the_standard_rated_net()
    {
        Assert.Throws<InvalidOperationException>(
            () => Pricing.Calculate([Line(1, 20.00m), Line(1, 50.00m, VatRate.Zero)], discount: 25.00m));
    }

    [Fact]
    public void A_line_needs_a_quantity()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => Pricing.Calculate([Line(0, 5.00m)], discount: 0m));
    }

    [Fact]
    public void An_invoice_needs_a_line()
    {
        Assert.Throws<ArgumentException>(() => Pricing.Calculate([], discount: 0m));
    }
}
