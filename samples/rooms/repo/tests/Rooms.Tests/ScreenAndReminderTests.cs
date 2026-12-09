using static Rooms.Tests.TestRooms;

namespace Rooms.Tests;

public sealed class ScreenAndReminderTests : IDisposable
{
    private readonly TestRooms _rooms = new(Utc(2026, 3, 3, 8, 30));

    public void Dispose() => _rooms.Dispose();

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
    public async Task Organisers_are_reminded_in_the_hour_before()
    {
        _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 9), Utc(2026, 3, 3, 10), 4);
        _rooms.Service.Book(_rooms.BoardRoom.Id, "tom", Utc(2026, 3, 3, 11), Utc(2026, 3, 3, 12), 4);
        var outbox = new Outbox();

        var sent = await new ReminderJob(_rooms.Repo, outbox, _rooms.Clock).RunAsync(CancellationToken.None);

        Assert.Equal(1, sent);
        Assert.Equal(["amira"], outbox.Sent);
    }

    [Fact]
    public void The_door_sign_shows_when_the_room_is_next_free()
    {
        _rooms.Service.Book(_rooms.BoardRoom.Id, "amira", Utc(2026, 3, 3, 8), Utc(2026, 3, 3, 9, 30), 4);

        var sign = new DoorSign(_rooms.Repo, _rooms.Clock).Render(_rooms.BoardRoom);

        Assert.Equal("Board Room\nGood morning\nIn use until 09:30\nUpdated 08:30", sign);
    }

    [Fact]
    public void Attachments_are_kept_per_booking()
    {
        var root = Directory.CreateTempSubdirectory("rooms-attachments-").FullName;
        try
        {
            var attachments = new Attachments(root);
            using var agenda = new MemoryStream("1. Budget"u8.ToArray());

            attachments.Save(42, "agenda.txt", agenda);

            Assert.Equal(["agenda.txt"], attachments.List(42));
            using var reader = new StreamReader(attachments.Open(42, "agenda.txt"));
            Assert.Equal("1. Budget", reader.ReadToEnd());
        }
        finally
        {
            Directory.Delete(root, recursive: true);
        }
    }
}
