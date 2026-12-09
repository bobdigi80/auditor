using System.Globalization;
using Microsoft.Data.Sqlite;

namespace Rooms;

public sealed class BookingRepository(Database db)
{
    private const string BookingColumns = "id, room_id, organiser, start_utc, end_utc, attendees";
    private const string WaitlistColumns =
        "id, room_id, requester, start_utc, end_utc, attendees, requested_at_utc";

    public long AddRoom(string name, int capacity, decimal hourlyRate)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            "INSERT INTO rooms (name, capacity, hourly_rate) VALUES ($name, $capacity, $rate) RETURNING id";
        command.Parameters.AddWithValue("$name", name);
        command.Parameters.AddWithValue("$capacity", capacity);
        command.Parameters.AddWithValue("$rate", hourlyRate);
        return (long)command.ExecuteScalar()!;
    }

    public Room? GetRoom(long id) => ListRooms().SingleOrDefault(room => room.Id == id);

    public IReadOnlyList<Room> ListRooms()
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = "SELECT id, name, capacity, hourly_rate FROM rooms ORDER BY name";
        using var reader = command.ExecuteReader();
        var rooms = new List<Room>();
        while (reader.Read())
        {
            rooms.Add(new Room(reader.GetInt64(0), reader.GetString(1), reader.GetInt32(2), reader.GetDecimal(3)));
        }
        return rooms;
    }

    public long Add(Booking booking)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = """
            INSERT INTO bookings (room_id, organiser, start_utc, end_utc, attendees)
            VALUES ($room, $organiser, $start, $end, $attendees)
            RETURNING id
            """;
        command.Parameters.AddWithValue("$room", booking.RoomId);
        command.Parameters.AddWithValue("$organiser", booking.Organiser);
        command.Parameters.AddWithValue("$start", Stamp(booking.StartUtc));
        command.Parameters.AddWithValue("$end", Stamp(booking.EndUtc));
        command.Parameters.AddWithValue("$attendees", booking.Attendees);
        return (long)command.ExecuteScalar()!;
    }

    public Booking? Get(long id) =>
        QueryBookings("WHERE id = $id", ("$id", id)).SingleOrDefault();

    /// <summary>Bookings for a room that touch the window from <paramref name="fromUtc"/> to <paramref name="toUtc"/>.</summary>
    public IReadOnlyList<Booking> ListForRoom(long roomId, DateTime fromUtc, DateTime toUtc) =>
        QueryBookings(
            "WHERE room_id = $room AND start_utc < $to AND end_utc > $from ORDER BY start_utc",
            ("$room", roomId),
            ("$from", Stamp(fromUtc)),
            ("$to", Stamp(toUtc)));

    public IReadOnlyList<Booking> ListStartingBetween(DateTime fromUtc, DateTime toUtc) =>
        QueryBookings(
            "WHERE start_utc >= $from AND start_utc < $to ORDER BY start_utc",
            ("$from", Stamp(fromUtc)),
            ("$to", Stamp(toUtc)));

    public void UpdateAttendees(long id, int attendees)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = "UPDATE bookings SET attendees = $attendees WHERE id = $id";
        command.Parameters.AddWithValue("$attendees", attendees);
        command.Parameters.AddWithValue("$id", id);
        command.ExecuteNonQuery();
    }

    public void Delete(long id)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = "DELETE FROM bookings WHERE id = $id";
        command.Parameters.AddWithValue("$id", id);
        command.ExecuteNonQuery();
    }

    public long AddToWaitlist(WaitlistEntry entry)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = """
            INSERT INTO waitlist (room_id, requester, start_utc, end_utc, attendees, requested_at_utc)
            VALUES ($room, $requester, $start, $end, $attendees, $requested)
            RETURNING id
            """;
        command.Parameters.AddWithValue("$room", entry.RoomId);
        command.Parameters.AddWithValue("$requester", entry.Requester);
        command.Parameters.AddWithValue("$start", Stamp(entry.StartUtc));
        command.Parameters.AddWithValue("$end", Stamp(entry.EndUtc));
        command.Parameters.AddWithValue("$attendees", entry.Attendees);
        command.Parameters.AddWithValue("$requested", Stamp(entry.RequestedAtUtc));
        return (long)command.ExecuteScalar()!;
    }

    public IReadOnlyList<WaitlistEntry> ListWaitlist(long roomId)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = $"SELECT {WaitlistColumns} FROM waitlist WHERE room_id = $room";
        command.Parameters.AddWithValue("$room", roomId);
        using var reader = command.ExecuteReader();
        var entries = new List<WaitlistEntry>();
        while (reader.Read())
        {
            entries.Add(
                new WaitlistEntry(
                    reader.GetInt64(0),
                    reader.GetInt64(1),
                    reader.GetString(2),
                    Utc(reader.GetString(3)),
                    Utc(reader.GetString(4)),
                    reader.GetInt32(5),
                    Utc(reader.GetString(6))));
        }
        return entries;
    }

    public void RemoveFromWaitlist(long id)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = "DELETE FROM waitlist WHERE id = $id";
        command.Parameters.AddWithValue("$id", id);
        command.ExecuteNonQuery();
    }

    private List<Booking> QueryBookings(string where, params (string Name, object Value)[] parameters)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = $"SELECT {BookingColumns} FROM bookings {where}";
        foreach (var (name, value) in parameters)
        {
            command.Parameters.AddWithValue(name, value);
        }
        using var reader = command.ExecuteReader();
        var bookings = new List<Booking>();
        while (reader.Read())
        {
            bookings.Add(
                new Booking(
                    reader.GetInt64(0),
                    reader.GetInt64(1),
                    reader.GetString(2),
                    Utc(reader.GetString(3)),
                    Utc(reader.GetString(4)),
                    reader.GetInt32(5)));
        }
        return bookings;
    }

    private static string Stamp(DateTime value) =>
        value.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture);

    private static DateTime Utc(string stamp) =>
        DateTime.SpecifyKind(
            DateTime.ParseExact(stamp, "yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture),
            DateTimeKind.Utc);
}
