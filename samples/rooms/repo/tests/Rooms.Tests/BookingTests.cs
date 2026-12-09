using static Rooms.Tests.TestRooms;

namespace Rooms.Tests;

public sealed class BookingTests : IDisposable
{
    private readonly TestRooms _rooms = new(Utc(2026, 3, 2, 8));

    public void Dispose() => _rooms.Dispose();

    [Fact]
    public void A_booking_is_saved()
    {
        var booking = _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 4);

        Assert.Equal(booking, _rooms.Repo.Get(booking.Id));
    }

    [Fact]
    public void Back_to_back_bookings_are_allowed()
    {
        _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 4);

        var next = _rooms.Service.Book(_rooms.BoardRoom.Id, "tom", Utc(2026, 3, 3, 10), Utc(2026, 3, 3, 11), 4);

        Assert.True(next.Id > 0);
    }

    [Fact]
    public void Overlapping_bookings_are_refused()
    {
        _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 4);

        Assert.Throws<BookingException>(
            () => _rooms.Service.Book(_rooms.BoardRoom.Id, "tom", Utc(2026, 3, 3, 9, 30), Utc(2026, 3, 3, 10, 30), 4));
    }

    [Fact]
    public void A_booking_cannot_hold_more_people_than_the_room()
    {
        Assert.Throws<BookingException>(
            () => _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 9));
    }

    [Fact]
    public void Times_in_local_time_are_refused()
    {
        var local = new DateTime(2026, 3, 3, 9, 0, 0, DateTimeKind.Local);

        Assert.Throws<ArgumentException>(
            () => _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", local, local.AddHours(1), 4));
    }

    [Fact]
    public void Attendees_can_be_changed()
    {
        var booking = _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 4);

        _rooms.Service.ChangeAttendees(booking.Id, 6);

        Assert.Equal(6, _rooms.Repo.Get(booking.Id)!.Attendees);
    }

    [Fact]
    public void A_weekly_series_books_each_week()
    {
        var series = new Series(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 2, 9), TimeSpan.FromHours(1), new DateOnly(2026, 3, 18), 4);

        var booked = _rooms.Service.BookSeries(series);

        Assert.Equal([Utc(2026, 3, 2, 9), Utc(2026, 3, 9, 9), Utc(2026, 3, 16, 9)], booked.Select(b => b.StartUtc));
    }

    [Fact]
    public void A_series_includes_its_last_date()
    {
        var series = new Series(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 2, 9), TimeSpan.FromHours(1), new DateOnly(2026, 3, 16), 4);

        Assert.True(series.Includes(new DateOnly(2026, 3, 16)));
        Assert.False(series.Includes(new DateOnly(2026, 3, 23)));
    }
}
