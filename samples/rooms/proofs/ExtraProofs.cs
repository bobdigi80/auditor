using Microsoft.Data.Sqlite;

namespace Rooms.Proofs;

/// <summary>
/// One test per known extra in answer_key.toml (spec 015): a real defect nobody planted, found by
/// the agent after the key was written. Named by its id, each asserts the WRONG behaviour, so it
/// passes while the defect is there and fails if it's fixed. One no test can observe has a
/// skipped test whose reason starts "n/a:".
/// </summary>
public sealed class ExtraProofs : IDisposable
{
    private readonly SqliteConnection _keepAlive;
    private readonly BookingRepository _repo;
    private readonly BookingService _service;
    private readonly Room _room;

    public ExtraProofs()
    {
        var db = new Database($"Data Source=extras-{Guid.NewGuid():N};Mode=Memory;Cache=Shared");
        _keepAlive = db.OpenConnection();
        db.EnsureSchema();
        _repo = new BookingRepository(db);
        var clock = TimeProvider.System;
        _service = new BookingService(_repo, new Waitlist(_repo, clock), clock);
        _room = _repo.GetRoom(_repo.AddRoom("Board Room", capacity: 8, hourlyRate: 30m))!;
    }

    public void Dispose() => _keepAlive.Dispose();

    private static DateTime Utc(int year, int month, int day, int hour, int minute = 0) =>
        new(year, month, day, hour, minute, 0, DateTimeKind.Utc);

    private sealed class Clock(DateTime utcNow) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => new(utcNow, TimeSpan.Zero);
        public override TimeZoneInfo LocalTimeZone => TimeZoneInfo.Utc;
    }

    /// <summary>A notifier whose delivery to one person always fails.</summary>
    private sealed class FailsFor(string person) : INotifier
    {
        public List<string> Sent { get; } = [];

        public Task NotifyAsync(string to, string message, CancellationToken cancellationToken)
        {
            if (to == person)
            {
                throw new InvalidOperationException($"Couldn't reach {to}.");
            }
            Sent.Add(to);
            return Task.CompletedTask;
        }
    }

    /// <summary>A stream that can only be read forwards, like a network upload.</summary>
    private sealed class ForwardOnly(long length) : Stream
    {
        private long _left = length;

        public override bool CanRead => true;
        public override bool CanSeek => false;
        public override bool CanWrite => false;
        public override long Length => throw new NotSupportedException();
        public override long Position
        {
            get => throw new NotSupportedException();
            set => throw new NotSupportedException();
        }

        public override int Read(byte[] buffer, int offset, int count)
        {
            var n = (int)Math.Min(count, _left);
            Array.Clear(buffer, offset, n);
            _left -= n;
            return n;
        }

        public override void Flush() { }
        public override long Seek(long offset, SeekOrigin origin) => throw new NotSupportedException();
        public override void SetLength(long value) => throw new NotSupportedException();
        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }

    [Fact]
    public void E01_a_file_over_the_limit_is_saved_when_the_stream_cannot_seek()
    {
        var root = Directory.CreateTempSubdirectory("rooms-extra-");
        try
        {
            using var upload = new ForwardOnly(Attachments.LargestFile + 1);

            var written = new Attachments(root.FullName).Save(7, "slides.pdf", upload);

            Assert.Equal(Attachments.LargestFile + 1, new FileInfo(written).Length);
        }
        finally
        {
            root.Delete(recursive: true);
        }
    }

    [Fact(Skip = "n/a: a race between two Book calls; a test can't make the check and the insert interleave")]
    public void E02_two_bookings_can_both_pass_the_overlap_check() { }

    [Fact]
    public void E03_a_series_that_fails_partway_leaves_its_earlier_meetings_booked()
    {
        _service.Book(_room.Id, "ben", Utc(2026, 7, 13, 9), Utc(2026, 7, 13, 10), 2);
        var series = new Series(_room.Id, "amira", Utc(2026, 7, 6, 9), TimeSpan.FromHours(1), new DateOnly(2026, 7, 27), 4);

        Assert.Throws<BookingException>(() => _service.BookSeries(series));

        var left = _repo.ListForRoom(_room.Id, Utc(2026, 7, 6, 0), Utc(2026, 7, 7, 0));
        Assert.Equal("amira", Assert.Single(left).Organiser);
    }

    [Fact]
    public void E04_a_room_booked_just_after_midnight_is_offered_for_a_slot_running_past_it()
    {
        _service.Book(_room.Id, "ben", Utc(2026, 7, 8, 0, 30), Utc(2026, 7, 8, 1, 30), 2);

        var free = new RoomSearch(_repo, new Closures([])).FindFree(Utc(2026, 7, 7, 23), Utc(2026, 7, 8, 1), 4);

        Assert.Contains(free, room => room.Id == _room.Id);
        // ...although booking it fails, because Book checks the whole slot.
        Assert.Throws<BookingException>(() => _service.Book(_room.Id, "amira", Utc(2026, 7, 7, 23), Utc(2026, 7, 8, 1), 4));
    }

    [Fact]
    public void E05_a_waitlist_entry_too_big_for_the_room_is_promoted_into_it()
    {
        var booking = _service.Book(_room.Id, "ben", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 4);
        // The queue lives in the repository, so any Waitlist on it is the one Cancel promotes from.
        new Waitlist(_repo, TimeProvider.System).Join(_room.Id, "amira", Utc(2026, 7, 7, 9), Utc(2026, 7, 7, 10), 30);

        var promoted = _service.Cancel(booking.Id).PromotedFromWaitlist;

        Assert.NotNull(promoted);
        Assert.Equal(30, promoted.Attendees);
        Assert.True(promoted.Attendees > _room.Capacity);
    }

    [Fact]
    public async Task E06_one_failed_reminder_stops_the_reminders_after_it()
    {
        var now = Utc(2026, 7, 6, 8, 30);
        _service.Book(_room.Id, "amira", now.AddMinutes(15), now.AddMinutes(75), 4);
        var other = _repo.GetRoom(_repo.AddRoom("Garden Room", capacity: 6, hourlyRate: 20m))!;
        _service.Book(other.Id, "ben", now.AddMinutes(30), now.AddMinutes(90), 4);
        var notifier = new FailsFor("amira");

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => new ReminderJob(_repo, notifier, new Clock(now)).RunAsync(CancellationToken.None));

        Assert.DoesNotContain("ben", notifier.Sent);
    }

    [Fact]
    public void E07_a_room_can_be_booked_on_a_day_the_building_is_shut()
    {
        var christmas = new DateOnly(2026, 12, 25);
        var closures = new Closures([new Closure(christmas, christmas, "Christmas Day")]);

        var free = new RoomSearch(_repo, closures).FindFree(Utc(2026, 12, 25, 9), Utc(2026, 12, 25, 10), 4);
        var booking = _service.Book(_room.Id, "amira", Utc(2026, 12, 25, 9), Utc(2026, 12, 25, 10), 4);

        Assert.Empty(free);
        Assert.True(closures.IsClosed(DateOnly.FromDateTime(booking.StartUtc)));
    }
}
