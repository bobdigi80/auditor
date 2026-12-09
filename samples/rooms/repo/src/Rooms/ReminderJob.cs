namespace Rooms;

public interface INotifier
{
    Task NotifyAsync(string person, string message, CancellationToken cancellationToken);
}

/// <summary>Reminds organisers about meetings starting in the next hour. The scheduler runs it every hour.</summary>
public sealed class ReminderJob(BookingRepository repo, INotifier notifier, TimeProvider clock)
{
    public static readonly TimeSpan Lead = TimeSpan.FromHours(1);

    public async Task<int> RunAsync(CancellationToken cancellationToken)
    {
        var now = clock.GetLocalNow().DateTime;
        var starting = repo.ListStartingBetween(now, now + Lead);
        foreach (var booking in starting)
        {
            var room = repo.GetRoom(booking.RoomId);
            await notifier.NotifyAsync(
                booking.Organiser,
                $"Your meeting in {room?.Name ?? "your room"} starts soon.",
                cancellationToken);
        }
        return starting.Count;
    }
}
