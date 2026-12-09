namespace Rooms;

public static class CancellationPolicy
{
    public const int FreeNoticeHours = 48;
    public const decimal LateCancellationShare = 0.5m;

    public static (bool Charged, decimal Charge) Assess(Booking booking, Room room, DateTime nowUtc)
    {
        var notice = booking.StartUtc - nowUtc;
        if (notice.Hours >= FreeNoticeHours)
        {
            return (false, 0m);
        }

        var fullPrice = (decimal)booking.Duration.TotalHours * room.HourlyRate;
        return (true, Math.Round(fullPrice * LateCancellationShare, 2, MidpointRounding.AwayFromZero));
    }
}
