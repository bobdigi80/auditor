namespace Invoicing;

/// <summary>
/// Builds "pay online" links. Anyone with the link can see and pay the invoice, so the token is
/// the only thing protecting it. See "Pay-online links" in README.md.
/// </summary>
public sealed class PaymentLinks(Uri baseAddress)
{
    private const int TokenLength = 24;
    private const string Alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";

    private readonly Random _random = new();

    public Uri Create(Invoice invoice) =>
        new(baseAddress, $"pay/{Uri.EscapeDataString(invoice.Number)}?token={NewToken()}");

    private string NewToken()
    {
        var token = new char[TokenLength];
        for (var i = 0; i < token.Length; i++)
        {
            token[i] = Alphabet[_random.Next(Alphabet.Length)];
        }
        return new string(token);
    }
}
