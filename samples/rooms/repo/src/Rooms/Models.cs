namespace Rooms;

public sealed record Room(long Id, string Name, int Capacity, decimal HourlyRate);

public sealed record Booking(
    long Id,
    long RoomId,
    string Organiser,
    DateTime StartUtc,
    DateTime EndUtc,
    int Attendees)
{
    public TimeSpan Duration => EndUtc - StartUtc;

    public bool Overlaps(DateTime startUtc, DateTime endUtc) => StartUtc < endUtc && startUtc < EndUtc;
}

public sealed record Series(
    long RoomId,
    string Organiser,
    DateTime FirstStartUtc,
    TimeSpan Length,
    DateOnly LastDate,
    int Attendees)
{
    public bool Includes(DateOnly date) =>
        date >= DateOnly.FromDateTime(FirstStartUtc)
        && date <= LastDate
        && date.DayOfWeek == FirstStartUtc.DayOfWeek;
}

public sealed record WaitlistEntry(
    long Id,
    long RoomId,
    string Requester,
    DateTime StartUtc,
    DateTime EndUtc,
    int Attendees,
    DateTime RequestedAtUtc);

public sealed record Closure(DateOnly From, DateOnly To, string Reason);

public sealed record CancellationResult(bool Charged, decimal Charge, Booking? PromotedFromWaitlist);

public sealed class BookingException(string message) : Exception(message);
