namespace Rooms;

/// <summary>Finds rooms that are free for a slot and big enough for the meeting.</summary>
public sealed class RoomSearch(BookingRepository repo, Closures closures)
{
    public IReadOnlyList<Room> FindFree(DateTime startUtc, DateTime endUtc, int attendees)
    {
        if (closures.IsClosed(DateOnly.FromDateTime(startUtc)))
        {
            return [];
        }

        var dayStartUtc = startUtc.Date;
        var dayEndUtc = dayStartUtc.AddDays(1);
        var free = new List<Room>();
        foreach (var room in repo.ListRooms().Where(room => room.Capacity >= attendees))
        {
            var busy = repo.ListForRoom(room.Id, dayStartUtc, dayEndUtc)
                .Any(booking => booking.StartUtc <= endUtc && startUtc <= booking.EndUtc);
            if (!busy)
            {
                free.Add(room);
            }
        }
        return free;
    }
}
