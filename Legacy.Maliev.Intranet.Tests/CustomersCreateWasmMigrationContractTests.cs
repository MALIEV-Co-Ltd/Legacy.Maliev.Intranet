using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Bunit;
using Legacy.Maliev.Intranet.Client.Features.Customers.Pages;
using Legacy.Maliev.Intranet.Contracts;
using Microsoft.AspNetCore.Components.Forms;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Localization;

namespace Legacy.Maliev.Intranet.Tests;

public sealed class CustomersCreateWasmMigrationContractTests
{
    [Fact]
    public void CustomersCreateSlice_IsLazyAuthorizedCsrfProtectedAndKeepsRetryKey()
    {
        var root = FindRoot();
        var featurePage = Path.Combine(root, "Legacy.Maliev.Intranet.Client.Features.Customers", "Pages", "CustomerCreate.razor");
        var workflow = Path.Combine(root, "Legacy.Maliev.Intranet.Server", "Customers", "CustomerAccountCreationService.cs");
        var clients = Path.Combine(root, "Legacy.Maliev.Intranet.Server", "Customers", "CustomerAccountCreationClients.cs");
        var requestContract = File.ReadAllText(Path.Combine(root, "Legacy.Maliev.Intranet.Contracts", "CustomerAccountCreationContracts.cs"));
        var bffProgram = File.ReadAllText(Path.Combine(root, "Legacy.Maliev.Intranet.Bff", "Program.cs"));

        Assert.True(File.Exists(featurePage), "The WASM customer-account creation route is missing.");
        var page = File.ReadAllText(featurePage);
        Assert.Contains("@page \"/Customers/Create\"", page, StringComparison.Ordinal);
        Assert.Contains("[Authorize", page, StringComparison.Ordinal);
        Assert.Contains("<EditForm", page, StringComparison.Ordinal);
        Assert.Contains("<ShadcnFormField", page, StringComparison.Ordinal);
        Assert.DoesNotContain("model.Password", page, StringComparison.Ordinal);
        Assert.DoesNotContain("model.ConfirmPassword", page, StringComparison.Ordinal);
        Assert.Contains("AccountNotificationDescription", page, StringComparison.Ordinal);
        Assert.Contains("[Required, Phone, StringLength(64)]", requestContract, StringComparison.Ordinal);
        Assert.Contains("Id=\"customer-create-telephone\" Label=\"@Text[\"Telephone\"]\" Error=\"@ValidationFor(() => model.Telephone)\" Required=\"true\"", page, StringComparison.Ordinal);
        Assert.Contains("customer-create__alert", File.ReadAllText(Path.Combine(root, "Legacy.Maliev.Intranet.Client.Features.Customers", "Pages", "CustomerCreate.razor.css")), StringComparison.Ordinal);
        Assert.Contains("submitting", page, StringComparison.Ordinal);
        Assert.Contains("request.Headers.Add(\"X-CSRF-TOKEN\", session.CsrfToken)", page, StringComparison.Ordinal);
        Assert.Contains("private Guid createOperationId = Guid.NewGuid()", page, StringComparison.Ordinal);
        Assert.Contains("editContext.OnFieldChanged += (_, _) => createOperationId = Guid.NewGuid()", page, StringComparison.Ordinal);
        Assert.Contains("editContext.NotifyFieldChanged(new FieldIdentifier(model, nameof(model.DateOfBirth)))", page, StringComparison.Ordinal);
        Assert.Contains("var payload = System.Text.Json.JsonSerializer.Serialize(model, System.Text.Json.JsonSerializerOptions.Web);", page, StringComparison.Ordinal);
        Assert.Contains("var operationId = createOperationId;", page, StringComparison.Ordinal);
        Assert.Contains("if (operationId != createOperationId || payload != System.Text.Json.JsonSerializer.Serialize(model, System.Text.Json.JsonSerializerOptions.Web))", page, StringComparison.Ordinal);
        Assert.Contains("request.Headers.Add(\"Idempotency-Key\", operationId.ToString(\"D\"))", page, StringComparison.Ordinal);
        Assert.Contains("new StringContent(payload, System.Text.Encoding.UTF8, \"application/json\")", page, StringComparison.Ordinal);
        Assert.Contains("HttpMethod.Post, \"/bff/customers\"", page, StringComparison.Ordinal);
        Assert.Contains("HttpStatusCode.Unauthorized", page, StringComparison.Ordinal);
        Assert.Contains("HttpStatusCode.Forbidden", page, StringComparison.Ordinal);
        Assert.Contains("HttpStatusCode.BadRequest", page, StringComparison.Ordinal);
        Assert.Contains("HttpStatusCode.Conflict", page, StringComparison.Ordinal);
        Assert.Contains("HttpStatusCode.TooManyRequests", page, StringComparison.Ordinal);
        Assert.Contains("NavigateToLogin", page, StringComparison.Ordinal);
        Assert.Contains("AlertRole=\"ShadcnAlertRole.Alert\"", page, StringComparison.Ordinal);
        Assert.DoesNotContain("<Mud", page, StringComparison.Ordinal);

        Assert.True(File.Exists(workflow), "The server-side profile/identity orchestration service is missing.");
        Assert.True(File.Exists(clients), "The server-only CustomerService and AuthService clients are missing.");
        var clientSource = File.ReadAllText(clients);
        Assert.Contains("/customers", clientSource, StringComparison.Ordinal);
        Assert.Contains("/auth/v1/customer-identities/", clientSource, StringComparison.Ordinal);
        Assert.Contains("JsonContent.Create", clientSource, StringComparison.Ordinal);
        Assert.Contains("message.Headers.Add(\"Idempotency-Key\", operationId.ToString(\"D\"))", clientSource, StringComparison.Ordinal);
        Assert.DoesNotContain("profiles.DeleteAsync", File.ReadAllText(workflow), StringComparison.Ordinal);
        Assert.Contains("MapPost(\"/bff/customers\"", bffProgram, StringComparison.Ordinal);
        Assert.Contains("CustomerAccountCreationService", bffProgram, StringComparison.Ordinal);
        Assert.Contains("AntiforgeryValidationFilter", bffProgram, StringComparison.Ordinal);
        Assert.Contains("LegacyEmployeePermissions.CustomersCreate", bffProgram, StringComparison.Ordinal);

        Assert.True(File.Exists(Path.Combine(root, "Legacy.Maliev.Intranet", "Pages", "Customers", "Create.cshtml")),
            "The compatibility Razor fallback must remain in this slice.");
    }

    [Fact]
    public async Task ManualRetry_ReusesOneKeyAndPayloadUntilAnEditAndRefreshesCsrfEachTime()
    {
        using var context = new BunitContext();
        context.Services.AddLocalization();
        context.JSInterop.Mode = JSRuntimeMode.Loose;
        using var transport = new CustomerCreationTransport();
        using var client = new HttpClient(transport) { BaseAddress = new Uri("https://localhost/") };
        context.Services.AddSingleton(client);
        var page = context.Render<CustomerCreate>();
        var edit = page.FindComponent<EditForm>().Instance.EditContext!;
        var model = Assert.IsType<CreateCustomerAccountRequest>(edit.Model);
        model.FirstName = "Synthetic";
        model.LastName = "Customer";
        model.Email = "fixture@example.invalid";
        model.Telephone = "0000000000";
        var original = JsonSerializer.Serialize(model, JsonSerializerOptions.Web);

        await page.Find("form").SubmitAsync();

        var first = Assert.Single(transport.Posts);
        Assert.NotEqual(Guid.Empty, first.Key);
        Assert.Equal(original, first.Body);
        Assert.Equal("controlled-1", first.Csrf);
        var labels = context.Services.GetRequiredService<IStringLocalizer<CustomerCreate>>();
        Assert.Contains(labels["ServiceUnavailable"].Value, page.Find("[role='alert']").TextContent, StringComparison.Ordinal);

        await page.Find("form").SubmitAsync();

        var retry = Assert.Single(transport.Posts.Skip(1));
        Assert.Equal(first.Key, retry.Key);
        Assert.Equal(first.Body, retry.Body);
        Assert.Equal("controlled-2", retry.Csrf);

        await page.InvokeAsync(() =>
        {
            model.FirstName = "Revised";
            edit.NotifyFieldChanged(new FieldIdentifier(model, nameof(model.FirstName)));
        });
        await page.Find("form").SubmitAsync();

        var revised = Assert.Single(transport.Posts.Skip(2));
        Assert.NotEqual(Guid.Empty, revised.Key);
        Assert.NotEqual(first.Key, revised.Key);
        Assert.NotEqual(original, revised.Body);
        Assert.Equal(JsonSerializer.Serialize(model, JsonSerializerOptions.Web), revised.Body);
        Assert.Equal("controlled-3", revised.Csrf);
        Assert.Equal(3, transport.Sessions);
    }

    private sealed class CustomerCreationTransport : HttpMessageHandler
    {
        public List<(Guid Key, string Body, string Csrf)> Posts { get; } = [];
        public int Sessions { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            if (request.RequestUri!.PathAndQuery == "/bff/session")
            {
                Assert.Equal(HttpMethod.Get, request.Method);
                return new HttpResponseMessage(HttpStatusCode.OK)
                {
                    Content = JsonContent.Create(new
                    {
                        isAuthenticated = true,
                        employeeId = "fixture",
                        displayName = "Synthetic",
                        roles = Array.Empty<string>(),
                        csrfToken = $"controlled-{++Sessions}",
                    }),
                };
            }

            Assert.Equal(HttpMethod.Post, request.Method);
            Assert.Equal("/bff/customers", request.RequestUri.PathAndQuery);
            Assert.Equal("application/json", request.Content!.Headers.ContentType?.MediaType);
            var key = Guid.ParseExact(Assert.Single(request.Headers.GetValues("Idempotency-Key")), "D");
            var csrf = Assert.Single(request.Headers.GetValues("X-CSRF-TOKEN"));
            Posts.Add((key, await request.Content.ReadAsStringAsync(cancellationToken), csrf));
            return new HttpResponseMessage(HttpStatusCode.ServiceUnavailable);
        }
    }

    private static string FindRoot()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null && !File.Exists(Path.Combine(directory.FullName, "Legacy.Maliev.Intranet.slnx")))
        {
            directory = directory.Parent;
        }

        return directory?.FullName ?? throw new DirectoryNotFoundException("Could not find repository root.");
    }
}
