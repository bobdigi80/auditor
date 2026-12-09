using System.Globalization;

namespace Invoicing;

public interface IEmailSender
{
    Task SendAsync(string to, string subject, string body, CancellationToken cancellationToken);
}

/// <summary>
/// Emails customers about overdue invoices. Run once a day by the scheduler.
/// </summary>
public sealed class ReminderService(
    InvoiceRepository invoices,
    CustomerRepository customers,
    IEmailSender email,
    TimeProvider clock)
{
    public int SendOverdueReminders()
    {
        var today = DateOnly.FromDateTime(clock.GetLocalNow().DateTime);
        var overdue = invoices.ListOverdue(today);
        foreach (var invoice in overdue)
        {
            SendReminder(invoice, today);
        }
        return overdue.Count;
    }

    private async void SendReminder(Invoice invoice, DateOnly today)
    {
        var customer = customers.Get(invoice.CustomerId)
            ?? throw new InvalidOperationException($"Customer {invoice.CustomerId} doesn't exist.");

        var daysLate = today.DayNumber - invoice.DueOn.DayNumber;
        var body = string.Create(
            CultureInfo.InvariantCulture,
            $"""
            Dear {customer.Name},

            Invoice {invoice.Number} for £{invoice.Balance:0.00} was due on {invoice.DueOn:d MMMM yyyy}
            and is now {daysLate} days overdue. Please pay it as soon as you can.
            """);

        await email.SendAsync(customer.Email, $"Invoice {invoice.Number} is overdue", body, CancellationToken.None);
    }
}
