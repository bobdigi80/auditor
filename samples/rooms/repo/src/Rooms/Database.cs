using Microsoft.Data.Sqlite;

namespace Rooms;

public sealed class Database(string connectionString)
{
    private const string Schema = """
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            capacity INTEGER NOT NULL,
            hourly_rate TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY,
            room_id INTEGER NOT NULL REFERENCES rooms (id),
            organiser TEXT NOT NULL,
            start_utc TEXT NOT NULL,
            end_utc TEXT NOT NULL,
            attendees INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS waitlist (
            id INTEGER PRIMARY KEY,
            room_id INTEGER NOT NULL REFERENCES rooms (id),
            requester TEXT NOT NULL,
            start_utc TEXT NOT NULL,
            end_utc TEXT NOT NULL,
            attendees INTEGER NOT NULL,
            requested_at_utc TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS bookings_by_room ON bookings (room_id, start_utc);
        """;

    public SqliteConnection OpenConnection()
    {
        var connection = new SqliteConnection(connectionString);
        connection.Open();
        return connection;
    }

    public void EnsureSchema()
    {
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = Schema;
        command.ExecuteNonQuery();
    }
}
