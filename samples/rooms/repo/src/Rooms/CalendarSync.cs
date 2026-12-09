using System.Net.Http.Json;

namespace Rooms;

/// <summary>Copies bookings to the company calendar, so they show in people's diaries.</summary>
public sealed class CalendarSync(Uri calendarService, Action<string> log)
{
    public async Task PushAsync(Booking booking, Room room, CancellationToken cancellationToken)
    {
        var client = new HttpClient { BaseAddress = calendarService, Timeout = TimeSpan.FromSeconds(10) };
        var calendarEvent = new
        {
            id = $"room-booking-{booking.Id}",
            title = $"{room.Name} ({booking.Attendees})",
            organiser = booking.Organiser,
            start = booking.StartUtc,
            end = booking.EndUtc,
        };

        try
        {
            using var response = await client.PostAsJsonAsync("events", calendarEvent, cancellationToken);
            response.EnsureSuccessStatusCode();
        }
        catch (HttpRequestException ex)
        {
            log($"Calendar push failed for booking {booking.Id}: {ex.Message}");
            throw new HttpRequestException($"Couldn't add booking {booking.Id} to the calendar: {ex.Message}");
        }
    }
}
