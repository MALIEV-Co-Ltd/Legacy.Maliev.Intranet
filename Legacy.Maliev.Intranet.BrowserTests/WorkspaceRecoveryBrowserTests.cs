using Legacy.Maliev.Intranet.BrowserTests.Infrastructure;
using Microsoft.Playwright;

namespace Legacy.Maliev.Intranet.BrowserTests;

[Collection(CustomerBrowserCollection.Name)]
public sealed class WorkspaceRecoveryBrowserTests(
    IntranetClientServerFixture server,
    PlaywrightFixture playwright)
{
    [Theory]
    [InlineData("AccessDenied", 375, "th-TH", "ไม่มีสิทธิ์เข้าถึง", "กลับไปเข้าสู่ระบบ", "/Login")]
    [InlineData("AccessDenied", 1440, "en-TH", "Access denied", "Return to sign in", "/Login")]
    [InlineData("not-found", 320, "en-TH", "Page not found", "Go to dashboard", "/Dashboard")]
    [InlineData("not-found", 768, "th-TH", "ไม่พบหน้าที่ต้องการ", "ไปที่แดชบอร์ด", "/Dashboard")]
    public async Task AnonymousRecovery_PreservesLocalizedKeyboardAndTouchNavigation(
        string path, int width, string culture, string heading, string action, string destination)
    {
        await using var context = await playwright.Browser.NewContextAsync(new()
        {
            ViewportSize = new() { Width = width, Height = 700 },
            ReducedMotion = ReducedMotion.Reduce,
            ColorScheme = width < 500 ? ColorScheme.Dark : ColorScheme.Light,
        });
        await context.AddInitScriptAsync($"localStorage.setItem('maliev_culture', '{culture}')");
        var page = await context.NewPageAsync();
        await page.RouteAsync("**/bff/session", route => route.FulfillAsync(new()
        {
            ContentType = "application/json",
            Body = "{\"isAuthenticated\":false,\"roles\":[],\"permissions\":[]}",
        }));
        await page.RouteAsync("https://accounts.google.com/**", route => route.AbortAsync());

        await page.GotoAsync(new Uri(server.BaseUri, path).AbsoluteUri);
        await page.GetByRole(AriaRole.Heading, new() { Name = heading, Level = 1, Exact = true }).WaitForAsync();
        var main = page.GetByRole(AriaRole.Main);
        Assert.Equal(1, await main.CountAsync());
        Assert.Contains(heading, await main.GetByRole(AriaRole.Alert).InnerTextAsync(), StringComparison.Ordinal);
        var link = main.GetByRole(AriaRole.Link, new() { Name = action, Exact = true });
        Assert.Equal(destination, await link.GetAttributeAsync("href"));
        Assert.True(await link.EvaluateAsync<bool>("link => link.getBoundingClientRect().height >= 44"));
        Assert.True(await main.EvaluateAsync<bool>("main => main.scrollWidth <= main.clientWidth + 1"));

        await main.FocusAsync();
        await page.Keyboard.PressAsync("Tab");
        Assert.True(await link.EvaluateAsync<bool>("""
            link => link.matches(':focus-visible') &&
                (getComputedStyle(link).outlineStyle !== 'none' || getComputedStyle(link).boxShadow !== 'none')
            """));
        Assert.False(await page.Locator("#blazor-error-ui").IsVisibleAsync());
    }
}
