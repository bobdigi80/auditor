using static Rooms.Tests.TestRooms;

namespace Rooms.Tests;

public sealed class RoomSearchTests : IDisposable
{
    private readonly TestRooms _rooms = new(Utc(2026, 3, 2, 8));

    public void Dispose() => _rooms.Dispose();

    [Fact]
    public void Search_finds_rooms_big_enough()
    {
        _rooms.Repo.AddRoom("Pod", capacity: 2, hourlyRate: 10m);
        var search = new RoomSearch(_rooms.Repo, new Closures([]));

        var free = search.FindFree(Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), attendees: 4);

        Assert.Equal(["Board Room"], free.Select(room => room.Name));
    }

    [Fact]
    public void Nothing_is_free_while_the_building_is_closed()
    {
        var closures = new Closures([new Closure(new DateOnly(2026, 12, 24), new DateOnly(2026, 12, 26), "Christmas")]);
        var search = new RoomSearch(_rooms.Repo, closures);

        Assert.Empty(search.FindFree(Utc(2026, 12, 26, 9), Utc(2026, 12, 26, 10), attendees: 2));
        Assert.True(closures.IsClosed(new DateOnly(2026, 12, 26)));
        Assert.False(closures.IsClosed(new DateOnly(2026, 12, 27)));
    }
}
