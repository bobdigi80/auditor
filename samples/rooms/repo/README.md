# Rooms

Meeting-room booking for an office building. Staff book rooms for meetings, set up weekly series, join a waitlist when a room is taken, and cancel when plans change. The library also drives the screens outside each room, sends reminders before meetings, keeps files attached to bookings and pushes bookings to the company calendar.

It's a class library. The intranet front end, the scheduler that runs the reminder job, and the screens call into it.

## Build and test

```
dotnet test
```

Needs the .NET 10 SDK.

## What's where

| Area | Code |
|---|---|
| Rooms, bookings, series, the waitlist | `Models.cs`, `BookingRepository.cs` |
| Making, changing and cancelling bookings | `BookingService.cs` |
| Finding a free room | `RoomSearch.cs` |
| Weekly series | `Recurrence.cs` |
| Late-cancellation charges | `CancellationPolicy.cs` |
| The waitlist | `Waitlist.cs` |
| Building closures | `Closures.cs` |
| Reminders | `ReminderJob.cs` |
| Attachments | `Attachments.cs` |
| Calendar sync | `CalendarSync.cs` |
| The screen outside each room | `DoorSign.cs` |
