using Microsoft.Data.Sqlite;

namespace Invoicing;

public sealed class CustomerRepository(Database db)
{
    private const string Columns = "id, name, email, terms_code";

    public long Add(string name, string email, string termsCode)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            "INSERT INTO customers (name, email, terms_code) VALUES ($name, $email, $terms) RETURNING id";
        command.Parameters.AddWithValue("$name", name);
        command.Parameters.AddWithValue("$email", email);
        command.Parameters.AddWithValue("$terms", termsCode);
        return (long)command.ExecuteScalar()!;
    }

    public Customer? Get(long id)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = $"SELECT {Columns} FROM customers WHERE id = $id";
        command.Parameters.AddWithValue("$id", id);
        return Read(command).SingleOrDefault();
    }

    public IReadOnlyList<Customer> FindByName(string text)
    {
        using var connection = db.OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            $"SELECT {Columns} FROM customers WHERE name LIKE '%{text}%' ORDER BY name";
        return Read(command);
    }

    private static List<Customer> Read(SqliteCommand command)
    {
        using var reader = command.ExecuteReader();
        var customers = new List<Customer>();
        while (reader.Read())
        {
            customers.Add(
                new Customer(
                    reader.GetInt64(0),
                    reader.GetString(1),
                    reader.GetString(2),
                    reader.GetString(3)));
        }
        return customers;
    }
}
