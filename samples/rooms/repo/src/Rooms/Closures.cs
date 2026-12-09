namespace Rooms;

/// <summary>Days the building is shut, such as bank holidays and the Christmas break.</summary>
public sealed class Closures(IEnumerable<Closure> closures)
{
    private readonly List<Closure> _closures = [.. closures];

    public bool IsClosed(DateOnly day) => _closures.Any(closure => closure.From <= day && day <= closure.To);

    public Closure? Covering(DateOnly day) =>
        _closures.FirstOrDefault(closure => closure.From <= day && day <= closure.To);
}
