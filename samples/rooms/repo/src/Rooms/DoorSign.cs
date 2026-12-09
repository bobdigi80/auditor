namespace Rooms;

/// <summary>The text on the small screen outside each room. Each screen runs in the building, on local time.</summary>
public sealed class DoorSign(BookingRepository repo, TimeProvider clock)
{
    public string Render(Room room)
    {
        var nowUtc = clock.GetUtcNow().UtcDateTime;
        var local = clock.GetLocalNow();

        var today = repo.ListForRoom(room.Id, nowUtc, nowUtc.AddHours(12));
        var current = today.FirstOrDefault(booking => booking.Overlaps(nowUtc, nowUtc.AddSeconds(1)));
        var next = today.FirstOrDefault(booking => booking.StartUtc > nowUtc);

        var status = (current, next) switch
        {
            ({ } meeting, _) => $"In use until {ToLocal(meeting.EndUtc):HH:mm}",
            (null, { } upcoming) => $"Free until {ToLocal(upcoming.StartUtc):HH:mm}",
            _ => "Free",
        };

        var greeting = local.TimeOfDay.Hours < 12 ? "Good morning" : local.TimeOfDay.Hours < 18 ? "Good afternoon" : "Good evening";

        return string.Join(
            '\n',
            room.Name,
            greeting,
            status,
            $"Updated {local:HH:mm}");
    }

    private DateTime ToLocal(DateTime utc) => TimeZoneInfo.ConvertTimeFromUtc(utc, clock.LocalTimeZone);
}
