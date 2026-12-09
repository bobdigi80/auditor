using Microsoft.Data.Sqlite;

namespace Rooms.Tests;

public sealed class FixedClock(DateTime utcNow, TimeZoneInfo? zone = null) : TimeProvider
{
    public DateTime UtcNow { get; set; } = utcNow;

    public override DateTimeOffset GetUtcNow() => new(UtcNow, TimeSpan.Zero);

    public override TimeZoneInfo LocalTimeZone => zone ?? TimeZoneInfo.Utc;
}

/// <summary>A private in-memory database for one test, with one room booked through the real services.</summary>
public sealed class TestRooms : IDisposable
{
    private readonly SqliteConnection _keepAlive;

    public TestRooms(DateTime utcNow, TimeZoneInfo? zone = null)
    {
        var db = new Database($"Data Source=rooms-{Guid.NewGuid():N};Mode=Memory;Cache=Shared");
        _keepAlive = db.OpenConnection();
        db.EnsureSchema();
        Clock = new FixedClock(utcNow, zone);
        Repo = new BookingRepository(db);
        Waitlist = new Waitlist(Repo, Clock);
        Service = new BookingService(Repo, Waitlist, Clock);
        BoardRoom = Repo.GetRoom(Repo.AddRoom("Board Room", capacity: 8, hourlyRate: 30m))!;
    }

    public FixedClock Clock { get; }
    public BookingRepository Repo { get; }
    public Waitlist Waitlist { get; }
    public BookingService Service { get; }
    public Room BoardRoom { get; }

    public static DateTime Utc(int year, int month, int day, int hour, int minute = 0) =>
        new(year, month, day, hour, minute, 0, DateTimeKind.Utc);

    public void Dispose() => _keepAlive.Dispose();
}
