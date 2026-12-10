namespace Invoicing.Proofs;

/// <summary>
/// One test per known extra in answer_key.toml (spec 015): a real defect nobody planted, found by
/// the agent after the key was written. Named by its id, each asserts the WRONG behaviour, so it
/// passes while the defect is there and fails if it's fixed. One no test can observe has a
/// skipped test whose reason starts "n/a:".
/// </summary>
public sealed class ExtraProofs
{
    [Fact]
    public void E01_a_terms_code_too_big_for_an_int_throws_instead_of_meaning_net_30()
    {
        // README: an unreadable terms code means net 30. "NET 30 DAYS" gets that; this doesn't.
        Assert.Equal(Terms.Net30, PaymentTerms.Parse("NET 30 DAYS"));
        Assert.Throws<OverflowException>(() => PaymentTerms.Parse("NET99999999999"));
    }

    [Fact(Skip = "n/a: a race between two RecordPayment calls; a test can't make the read and the write interleave")]
    public void E02_two_payments_at_once_can_overwrite_each_others_amount_paid() { }
}
