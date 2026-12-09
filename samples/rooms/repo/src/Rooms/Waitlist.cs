namespace Rooms;

/// <summary>People waiting for a room that was already booked when they asked.</summary>
public sealed class Waitlist(BookingRepository repo, TimeProvider clock)
{
    public WaitlistEntry Join(long roomId, string requester, DateTime startUtc, DateTime endUtc, int attendees)
    {
        var entry = new WaitlistEntry(0, roomId, requester, startUtc, endUtc, attendees, clock.GetUtcNow().UtcDateTime);
        return entry with { Id = repo.AddToWaitlist(entry) };
    }

    /// <summary>Where an entry is in the queue for its slot, starting at 1.</summary>
    public int PositionOf(WaitlistEntry entry)
    {
        var queue = WaitingFor(entry.RoomId, entry.StartUtc, entry.EndUtc)
            .OrderBy(other => other.RequestedAtUtc)
            .ToList();
        return queue.FindIndex(other => other.Id == entry.Id) + 1;
    }

    /// <summary>Gives a freed slot to someone waiting for it, if anyone is.</summary>
    public Booking? PromoteInto(Booking freed)
    {
        var next = WaitingFor(freed.RoomId, freed.StartUtc, freed.EndUtc)
            .OrderByDescending(entry => entry.RequestedAtUtc)
            .FirstOrDefault();
        if (next is null)
        {
            return null;
        }

        var booking = new Booking(0, next.RoomId, next.Requester, next.StartUtc, next.EndUtc, next.Attendees);
        booking = booking with { Id = repo.Add(booking) };
        repo.RemoveFromWaitlist(next.Id);
        return booking;
    }

    private IEnumerable<WaitlistEntry> WaitingFor(long roomId, DateTime startUtc, DateTime endUtc) =>
        repo.ListWaitlist(roomId).Where(entry => entry.StartUtc >= startUtc && entry.EndUtc <= endUtc);
}
