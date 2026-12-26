using System.Collections.Concurrent;
using System.Globalization;
using System.Text.Json;
using Legacy.Maliev.Intranet.BrowserTests.Infrastructure;
using Microsoft.AspNetCore.WebUtilities;
using Microsoft.Playwright;

namespace Legacy.Maliev.Intranet.BrowserTests;

[Collection(CustomerBrowserCollection.Name)]
public sealed class WorkspaceDiagnosticsBrowserTests(
    IntranetClientServerFixture server,
    PlaywrightFixture playwright)
{
    [Fact]
    public async Task DiagnosticsGrid_UsesServerQueriesAndKeepsControlsReachable()
    {
        await using var context = await playwright.Browser.NewContextAsync(new()
        {
            ViewportSize = new() { Width = 1440, Height = 900 },
            ReducedMotion = ReducedMotion.Reduce,
        });
        var page = await context.NewPageAsync();
        var requests = new ConcurrentQueue<string>();
        await StubSessionAsync(page, permitted: true);
        await page.RouteAsync("**/bff/diagnostics/events?*", route =>
        {
            var uri = new Uri(route.Request.Url);
            requests.Enqueue(route.Request.Method + " " + uri.PathAndQuery);
            var query = QueryHelpers.ParseQuery(uri.Query);
            var index = int.Parse(query["index"].ToString(), CultureInfo.InvariantCulture);
            var size = int.Parse(query["size"].ToString(), CultureInfo.InvariantCulture);
            var items = Enumerable.Range((index - 1) * size + 1, size).Select(id => new
            {
                id,
                level = "Error",
                code = "HTTP_503",
                category = "Requests",
                path = "/orders/{id}",
                correlationId = $"reference-{id}",
                timestamp = "2030-08-01T10:30:00Z",
            });
            return route.FulfillAsync(new()
            {
                ContentType = "application/json",
                Body = JsonSerializer.Serialize(new
                {
                    items,
                    pageIndex = index,
                    totalPages = 200 / size,
                    totalRecords = 200,
                    hasNextPage = index * size < 200,
                    hasPreviousPage = index > 1,
                }),
            });
        });

        await page.GotoAsync(new Uri(server.BaseUri, "Server/ErrorReport?sort=LogLevel_Descending&index=2&size=25").AbsoluteUri);
        var table = page.GetByRole(AriaRole.Table, new() { Name = "Recent diagnostic events" });
        await table.GetByText("reference-26", new() { Exact = true }).WaitForAsync();
        Assert.Equal(25, await table.Locator("tbody tr").CountAsync());
        Assert.Equal("Level", (await table.Locator("th[aria-sort=descending]").InnerTextAsync()).Trim());
        Assert.True(await page.Locator("a[href='/Server/ErrorReport']").First.IsVisibleAsync());
        var history = await page.EvaluateAsync<int>("history.length");

        await Button(page, "Level").PressAsync("Enter");
        await table.GetByText("reference-1", new() { Exact = true }).WaitForAsync();
        Assert.Equal("Level", (await table.Locator("th[aria-sort=ascending]").InnerTextAsync()).Trim());
        var search = page.GetByRole(AriaRole.Searchbox, new() { Name = "Search code, category, path, or correlation ID" });
        await search.FillAsync("  A & B  ");
        await page.WaitForURLAsync(url => url.Contains("search=A%20%26%20B", StringComparison.Ordinal));
        await page.GetByText("Page 1 of 8", new() { Exact = true }).WaitForAsync();
        Assert.True(await search.EvaluateAsync<bool>("el => el === document.activeElement"));

        await Button(page, "Columns").PressAsync("Enter");
        var category = page.GetByRole(AriaRole.Checkbox, new() { Name = "Category" });
        await category.UncheckAsync();
        await category.PressAsync("Escape");
        Assert.True(await Button(page, "Columns").EvaluateAsync<bool>("el => el === document.activeElement"));
        Assert.Equal(0, await table.GetByRole(AriaRole.Columnheader, new() { Name = "Category" }).CountAsync());
        Assert.Equal(1, await table.GetByRole(AriaRole.Columnheader, new() { Name = "Timestamp" }).CountAsync());

        await Button(page, "Last").ClickAsync();
        await table.GetByText("reference-200", new() { Exact = true }).WaitForAsync();
        Assert.True(await Button(page, "Next").IsDisabledAsync());
        await page.GetByRole(AriaRole.Combobox, new() { Name = "Rows per page" }).SelectOptionAsync("100");
        await table.GetByText("reference-100", new() { Exact = true }).WaitForAsync();
        Assert.Equal(100, await table.Locator("tbody tr").CountAsync());
        Assert.True(await Button(page, "Previous").IsDisabledAsync());
        await Button(page, "Expand diagnostic 1").PressAsync("Enter");
        await Button(page, "Expand diagnostic 2").PressAsync("Space");
        Assert.Equal(1, await table.Locator("dl").CountAsync());
        Assert.Contains("reference-2", await table.Locator("dl").InnerTextAsync(), StringComparison.Ordinal);
        await Button(page, "Collapse diagnostic 2").PressAsync("Escape");
        Assert.Equal(0, await table.Locator("dl").CountAsync());
        Assert.True(await Button(page, "Expand diagnostic 2").EvaluateAsync<bool>("el => el === document.activeElement"));
        Assert.Equal(history, await page.EvaluateAsync<int>("history.length"));
        Assert.False(await page.Locator("#blazor-error-ui").IsVisibleAsync());
        Assert.Equal(new[]
        {
            "GET /bff/diagnostics/events?sort=LogLevel_Descending&search=&index=2&size=25",
            "GET /bff/diagnostics/events?sort=LogLevel_Ascending&search=&index=1&size=25",
            "GET /bff/diagnostics/events?sort=LogLevel_Ascending&search=A%20%26%20B&index=1&size=25",
            "GET /bff/diagnostics/events?sort=LogLevel_Ascending&search=A%20%26%20B&index=8&size=25",
            "GET /bff/diagnostics/events?sort=LogLevel_Ascending&search=A%20%26%20B&index=1&size=100",
        }, requests.ToArray());
    }

    [Fact]
    public async Task DeniedDiagnostics_DoesNotExposeNavigationOrResponseData()
    {
        await using var context = await playwright.Browser.NewContextAsync();
        var page = await context.NewPageAsync();
        await StubSessionAsync(page, permitted: false);
        await page.RouteAsync("**/bff/diagnostics/events?*", route => route.FulfillAsync(new()
        {
            Status = 403,
            Body = "private-service-detail",
        }));

        await page.GotoAsync(new Uri(server.BaseUri, "Server/ErrorReport").AbsoluteUri);

        var main = page.GetByRole(AriaRole.Main);
        var alert = main.GetByRole(AriaRole.Alert);
        await alert.WaitForAsync();
        Assert.Equal("You do not have access to operational diagnostics.", (await alert.InnerTextAsync()).Trim());
        Assert.DoesNotContain("private-service-detail", await main.InnerTextAsync(), StringComparison.Ordinal);
        Assert.Equal(0, await page.Locator("a[href='/Server/ErrorReport']").CountAsync());
        Assert.Equal(0, await main.GetByRole(AriaRole.Table).CountAsync());
        Assert.Equal(0, await main.GetByRole(AriaRole.Searchbox).CountAsync());
        Assert.False(await page.Locator("#blazor-error-ui").IsVisibleAsync());
    }

    private static ILocator Button(IPage page, string label) =>
        page.GetByRole(AriaRole.Button, new() { Name = label, Exact = true });

    private static async Task StubSessionAsync(IPage page, bool permitted)
    {
        await page.RouteAsync("https://accounts.google.com/**", route => route.AbortAsync());
        await page.RouteAsync("**/bff/session", route => route.FulfillAsync(new()
        {
            ContentType = "application/json",
            Body = JsonSerializer.Serialize(new
            {
                isAuthenticated = true,
                employeeId = "test-employee",
                displayName = "Test Employee",
                roles = new[] { "Employee" },
                permissions = permitted ? new[] { "legacy-intranet.diagnostics.read" } : Array.Empty<string>(),
            }),
        }));
    }
}
