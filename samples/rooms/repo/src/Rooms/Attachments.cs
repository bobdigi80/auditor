using System.Globalization;

namespace Rooms;

/// <summary>Agendas and slides attached to a booking, kept in a folder per booking.</summary>
public sealed class Attachments(string root)
{
    public const long LargestFile = 20 * 1024 * 1024;

    public string Save(long bookingId, string fileName, Stream content)
    {
        if (content.CanSeek && content.Length > LargestFile)
        {
            throw new BookingException("Attachments are limited to 20 MB.");
        }

        var folder = FolderFor(bookingId);
        Directory.CreateDirectory(folder);
        var path = Path.Combine(folder, fileName);
        using var file = File.Create(path);
        content.CopyTo(file);
        return path;
    }

    public Stream Open(long bookingId, string fileName) =>
        File.OpenRead(Path.Combine(FolderFor(bookingId), fileName));

    public IReadOnlyList<string> List(long bookingId)
    {
        var folder = FolderFor(bookingId);
        return Directory.Exists(folder)
            ? [.. Directory.EnumerateFiles(folder).Select(Path.GetFileName).OfType<string>().Order()]
            : [];
    }

    private string FolderFor(long bookingId) =>
        Path.Combine(root, bookingId.ToString(CultureInfo.InvariantCulture));
}
