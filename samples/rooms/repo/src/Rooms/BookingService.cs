namespace Rooms;

public sealed class BookingService(BookingRepository repo, Waitlist waitlist, TimeProvider clock)
{
    public static readonly TimeSpan LongestBooking = TimeSpan.FromHours(10);

    public Booking Book(long roomId, string organiser, DateTime startUtc, DateTime endUtc, int attendees)
    {
        CheckSlot(startUtc, endUtc);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(attendees);

        var room = repo.GetRoom(roomId) ?? throw new BookingException($"Room {roomId} doesn't exist.");
        if (attendees > room.Capacity)
        {
            throw new BookingException($"{room.Name} holds {room.Capacity}; {attendees} won't fit.");
        }
        if (repo.ListForRoom(roomId, startUtc, endUtc).Any(other => other.Overlaps(startUtc, endUtc)))
        {
            throw new BookingException($"{room.Name} is already booked then.");
        }

        var booking = new Booking(0, roomId, organiser, startUtc, endUtc, attendees);
        return booking with { Id = repo.Add(booking) };
    }

    public IReadOnlyList<Booking> BookSeries(Series series)
    {
        var booked = new List<Booking>();
        foreach (var startUtc in Recurrence.ExpandWeekly(series.FirstStartUtc, series.LastDate))
        {
            booked.Add(Book(series.RoomId, series.Organiser, startUtc, startUtc + series.Length, series.Attendees));
        }
        return booked;
    }

    public Booking ChangeAttendees(long bookingId, int attendees)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(attendees);

        var booking = repo.Get(bookingId) ?? throw new BookingException($"Booking {bookingId} doesn't exist.");
        repo.UpdateAttendees(bookingId, attendees);
        return booking with { Attendees = attendees };
    }

    public CancellationResult Cancel(long bookingId)
    {
        var booking = repo.Get(bookingId) ?? throw new BookingException($"Booking {bookingId} doesn't exist.");
        var room = repo.GetRoom(booking.RoomId)!;

        var (charged, charge) = CancellationPolicy.Assess(booking, room, clock.GetUtcNow().UtcDateTime);
        repo.Delete(bookingId);
        var promoted = waitlist.PromoteInto(booking);
        return new CancellationResult(charged, charge, promoted);
    }

    private static void CheckSlot(DateTime startUtc, DateTime endUtc)
    {
        if (startUtc.Kind != DateTimeKind.Utc || endUtc.Kind != DateTimeKind.Utc)
        {
            throw new ArgumentException("Booking times are stored in UTC.");
        }
        if (endUtc <= startUtc)
        {
            throw new BookingException("A booking ends after it starts.");
        }
        if (endUtc - startUtc > LongestBooking)
        {
            throw new BookingException($"Bookings are limited to {LongestBooking.TotalHours} hours.");
        }
    }
}
