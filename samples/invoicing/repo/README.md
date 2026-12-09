# Invoicing

A small invoicing service for a business that sells to trade customers on account. It keeps customers and invoices in SQLite, works out totals and VAT, sets due dates from each customer's payment terms, records payments and credit notes, sends reminders for overdue invoices, creates "pay online" links and exports invoices to CSV.

It's a class library; the web front end and the email gateway live elsewhere and call into it.

## Build and test

```
dotnet test
```

Needs the .NET 10 SDK.

## Billing rules

These are the rules the finance team signed off. The code should follow them exactly.

### Prices and VAT
- Unit prices are net of VAT, in pounds, to the penny.
- Each line has a VAT rate: **standard** (20%), **reduced** (5%) or **zero** (0%).
- VAT is worked out once per rate on the whole invoice, not per line: add up the net of all the lines at that rate, multiply by the rate, and round to the penny. **Halves round away from zero**, so 0.505 becomes 0.51, as HMRC expects.

### Discounts
- A discount is a **fixed amount** in pounds, agreed with the customer.
- It comes off the net of the standard-rated lines **before VAT is worked out**, so the customer doesn't pay VAT on money they aren't charged.
- It can't be more than the net of the standard-rated lines.

### Payment terms
Each customer has a terms code:
- `NETn`: due *n* days after the invoice date (`NET14`, `NET30`).
- `EOM`: due on the last day of the month after the invoice date. An invoice dated 15 March is due on 30 April.
- Anything else, including codes on records imported from the old system such as `NET 30 DAYS`, means net 30.

### Payments and credit notes
- An invoice can be paid in several parts. Each payment must be more than zero and can't be more than the balance still owed.
- A credit note reduces the balance in the same way as a payment.
- An invoice is **paid** when its payments and credit notes together cover its total. Until then it's **part paid**, once anything has been received.
- An invoice is **overdue** when it isn't paid and its due date has passed.

### Pay-online links
Each link carries a random token that lets anyone holding the link see the invoice and pay it, without logging in. Tokens must not be guessable.
