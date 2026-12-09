using static Rooms.Tests.TestRooms;

namespace Rooms.Tests;

public sealed class CancellationTests : IDisposable
{
    private readonly TestRooms _rooms = new(Utc(2026, 3, 3, 7));

    public void Dispose() => _rooms.Dispose();

    [Fact]
    public void Cancelling_on_the_day_costs_half_the_booking()
    {
        var booking = _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 11), 4);

        var result = _rooms.Service.Cancel(booking.Id);

        Assert.True(result.Charged);
        Assert.Equal(30.00m, result.Charge);
        Assert.Null(_rooms.Repo.Get(booking.Id));
    }

    [Fact]
    public void A_cancelled_slot_goes_to_the_waitlist()
    {
        var booking = _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 4);
        _rooms.Waitlist.Join(_rooms.BoardRoom.Id, "tom", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 3);

        var result = _rooms.Service.Cancel(booking.Id);

        Assert.Equal("tom", result.PromotedFromWaitlist?.Organiser);
        Assert.Empty(_rooms.Repo.ListWaitlist(_rooms.BoardRoom.Id));
    }

    [Fact]
    public void The_first_to_join_is_first_in_the_queue()
    {
        var first = _rooms.Waitlist.Join(_rooms.BoardRoom.Id, "tom", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 3);
        _rooms.Clock.UtcNow = _rooms.Clock.UtcNow.AddMinutes(5);
        var second = _rooms.Waitlist.Join(_rooms.BoardRoom.Id, "priya", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 2);

        Assert.Equal(1, _rooms.Waitlist.PositionOf(first));
        Assert.Equal(2, _rooms.Waitlist.PositionOf(second));
    }
}
