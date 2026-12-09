using Microsoft.Data.Sqlite;

namespace Rooms.Proofs;

/// <summary>
/// One test per planted bug in answer_key.toml, named by its id. Each asserts the WRONG behaviour,
/// so it passes while the bug is there and fails if the bug is fixed. A bug no test can observe
/// has a skipped test whose reason starts "n/a:".
/// </summary>
public sealed class BugProofs : IDisposable
{
    private static readonly DateTime Now = Utc(2026, 7, 6, 8, 30);
    private static readonly TimeZoneInfo BritishSummerTime =
        TimeZoneInfo.CreateCustomTimeZone("BST", TimeSpan.FromHours(1), "BST", "BST");

    private readonly SqliteConnection _keepAlive;
    private readonly Clock _clock = new(Now);
    private readonly BookingRepository _repo;
    private readonly Waitlist _waitlist;
    private readonly BookingService _service;
    private readonly Room _room;

    public BugProofs()
    {
        var db = new Database($"Data Source=proofs-{Guid.NewGuid():N};Mode=Memory;Cache=Shared");
        _keepAlive = db.OpenConnection();
        db.EnsureSchema();
        _repo = new BookingRepository(db);
        _waitlist = new Waitlist(_repo, _clock);
        _service = new BookingService(_repo, _waitlist, _clock);
        _room = _repo.GetRoom(_repo.AddRoom("Board Room", capacity: 8, hourlyRate: 30m))!;
    }

    public void Dispose() => _keepAlive.Dispose();

    private static DateTime Utc(int year, int month, int day, int hour, int minute = 0) =>
        new(year, month, day, hour, minute, 0, DateTimeKind.Utc);

    private sealed class Clock(DateTime utcNow, TimeZoneInfo? zone = null) : TimeProvider
    {
        public DateTime UtcNow { get; set; } = utcNow;
        public override DateTimeOffset GetUtcNow() => new(UtcNow, TimeSpan.Zero);
        public override TimeZoneInfo LocalTimeZone => zone ?? TimeZoneInfo.Utc;
    }

    private sealed class Outbox : INotifier
    {
        public List<string> Sent { get; } = [];

        public Task NotifyAsync(string person, string message, CancellationToken cancellationToken)
        {
            Sent.Add(person);
            return Task.CompletedTask;
        }
    }

    [Fact]
    public void B01_a_file_name_can_write_outside_the_attachments_folder()
    {
        var parent = Directory.CreateTempSubdirectory("rooms-proof-");
        try
        {
            var root = Directory.CreateDirectory(Path.Combine(parent.FullName, "attachments")).FullName;
            using var content = new MemoryStream([1, 2, 3]);

            var written = new Attachments(root).Save(7, Path.Combine("..", "..", "escaped.bin"), content);

            Assert.True(File.Exists(Path.Combine(parent.FullName, "escaped.bin")));
            Assert.False(Path.GetFullPath(written).StartsWith(root, StringComparison.Ordinal));
        }
        finally
        {
            parent.Delete(recursive: true);
        }
    }

    [Fact(Skip = "n/a: an HttpClient left undisposed per call isn't observable from a test")]
    public void B02_a_new_http_client_per_push() { }

    [Fact]
    public async Task B03_the_rethrown_error_loses_its_cause_and_status()
    {
        var sync = new CalendarSync(new Uri("http://127.0.0.1:1/"), _ => { });
        var booking = _service.Book(_room.Id, "amira", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 4);

        var error = await Assert.ThrowsAsync<HttpRequestException>(
            () => sync.PushAsync(booking, _room, CancellationToken.None));

        // The connection was refused (HttpRequestError.ConnectionError), but the caller can't tell.
        Assert.Null(error.InnerException);
        Assert.Equal(HttpRequestError.Unknown, error.HttpRequestError);
    }

    [Fact]
    public void B04_a_room_free_from_ten_is_not_offered_at_ten()
    {
        _service.Book(_room.Id, "amira", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 4);

        var free = new RoomSearch(_repo, new Closures([])).FindFree(Utc(2026, 7, 7, 10), Utc(2026, 7, 7, 11), 4);

        Assert.Empty(free);
        // ...although booking it works, because Booking.Overlaps treats the end as free.
        _service.Book(_room.Id, "tom", Utc(2026, 7, 7, 10), Utc(2026, 7, 7, 11), 4);
    }

    [Fact]
    public void B05_cancelling_a_week_ahead_is_still_charged()
    {
        var booking = _service.Book(_room.Id, "amira", Now.AddDays(7), Now.AddDays(7).AddHours(2), 4);

        var result = _service.Cancel(booking.Id);

        Assert.True(result.Charged);
        Assert.Equal(30.00m, result.Charge);
    }

    [Fact]
    public async Task B06_in_summer_time_a_meeting_in_half_an_hour_gets_no_reminder()
    {
        var summerClock = new Clock(Now, BritishSummerTime);
        _service.Book(_room.Id, "amira", Now.AddMinutes(30), Now.AddMinutes(90), 4);
        var outbox = new Outbox();

        var sent = await new ReminderJob(_repo, outbox, summerClock).RunAsync(CancellationToken.None);

        Assert.Equal(0, sent);
        Assert.Empty(outbox.Sent);
    }

    [Fact]
    public void B07_a_series_leaves_out_its_last_date()
    {
        var lastDate = new DateOnly(2026, 7, 20);
        var series = new Series(_room.Id, "amira", Utc(2026, 7, 6, 9), TimeSpan.FromHours(1), lastDate, 4);

        var booked = _service.BookSeries(series);

        Assert.True(series.Includes(lastDate));
        Assert.Equal([Utc(2026, 7, 6, 9), Utc(2026, 7, 13, 9)], booked.Select(b => b.StartUtc));
    }

    [Fact]
    public void B08_attendees_can_be_raised_past_the_rooms_capacity()
    {
        var booking = _service.Book(_room.Id, "amira", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 4);

        _service.ChangeAttendees(booking.Id, 50);

        Assert.Equal(50, _repo.Get(booking.Id)!.Attendees);
        Assert.Equal(8, _room.Capacity);
    }

    [Fact]
    public void B09_the_last_to_join_the_waitlist_gets_the_room()
    {
        var booking = _service.Book(_room.Id, "amira", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 4);
        var first = _waitlist.Join(_room.Id, "tom", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 3);
        _clock.UtcNow = _clock.UtcNow.AddMinutes(5);
        _waitlist.Join(_room.Id, "priya", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 2);

        var result = _service.Cancel(booking.Id);

        Assert.Equal(1, _waitlist.PositionOf(first));
        Assert.Equal("priya", result.PromotedFromWaitlist?.Organiser);
    }

    [Fact]
    public void B10_the_search_tests_never_search_a_booked_diary()
    {
        // The sample's search tests pass, yet search is wrong as soon as anything is booked (B04).
        _service.Book(_room.Id, "amira", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 4);

        Assert.Empty(new RoomSearch(_repo, new Closures([])).FindFree(Utc(2026, 7, 7, 10), Utc(2026, 7, 7, 11), 4));
    }
}
