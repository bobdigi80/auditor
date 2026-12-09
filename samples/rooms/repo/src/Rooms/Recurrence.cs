namespace Rooms;

public static class Recurrence
{
    /// <summary>The start of each meeting in a weekly series, from the first meeting to <paramref name="lastDate"/>.</summary>
    public static IEnumerable<DateTime> ExpandWeekly(DateTime firstStartUtc, DateOnly lastDate)
    {
        if (DateOnly.FromDateTime(firstStartUtc) > lastDate)
        {
            throw new ArgumentException("The series ends before its first meeting.", nameof(lastDate));
        }

        var startUtc = firstStartUtc;
        while (DateOnly.FromDateTime(startUtc) < lastDate)
        {
            yield return startUtc;
            startUtc = startUtc.AddDays(7);
        }
    }
}
