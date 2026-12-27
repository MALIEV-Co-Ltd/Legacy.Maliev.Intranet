using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Web;

namespace Legacy.Maliev.Intranet.Client.Shared.Components;

public partial class WorkspaceGrid<TItem> : IDisposable
{
    [Parameter, EditorRequired] public string Id { get; set; } = string.Empty;
    [Parameter, EditorRequired] public string TableLabel { get; set; } = string.Empty;
    [Parameter, EditorRequired] public string FilterLabel { get; set; } = string.Empty;
    [Parameter, EditorRequired] public string RefreshLabel { get; set; } = string.Empty;
    [Parameter, EditorRequired] public string LoadingLabel { get; set; } = string.Empty;
    [Parameter, EditorRequired] public string EmptyLabel { get; set; } = string.Empty;
    [Parameter, EditorRequired] public string PagesLabel { get; set; } = string.Empty;
    [Parameter, EditorRequired] public string ActionsLabel { get; set; } = string.Empty;
    [Parameter, EditorRequired] public Func<TItem, string> ExpandLabel { get; set; } = default!;
    [Parameter, EditorRequired] public Func<TItem, string> CollapseLabel { get; set; } = default!;
    [Parameter, EditorRequired] public Func<TItem, string> RowKey { get; set; } = default!;
    [Parameter, EditorRequired] public RenderFragment<TItem> QuickViewContent { get; set; } = default!;
    [Parameter, EditorRequired] public IReadOnlyList<WorkspaceGridColumn<TItem>> Columns { get; set; } = [];
    [Parameter, EditorRequired] public IReadOnlyList<TItem> Items { get; set; } = [];
    [Parameter, EditorRequired] public int TotalCount { get; set; }
    [Parameter, EditorRequired] public int PageCount { get; set; }
    [Parameter, EditorRequired] public IReadOnlyList<int> PageSizeOptions { get; set; } = [];
    [Parameter, EditorRequired] public WorkspaceGridQuery Query { get; set; } = default!;
    [Parameter, EditorRequired] public EventCallback<WorkspaceGridQuery> RequestChanged { get; set; }
    [Parameter, EditorRequired] public EventCallback Refresh { get; set; }
    [Parameter] public bool Loading { get; set; }
    [Parameter] public string? Error { get; set; }

    private readonly HashSet<string> hidden = new(StringComparer.Ordinal);
    private WorkspaceGridColumn<TItem>[] visible = [];
    private WorkspaceButton? picker;
    private WorkspaceGridQuery? applied;
    private CancellationTokenSource? pendingFilter;
    private string draft = string.Empty;
    private string? openRow;
    private int knownPageCount;
    private bool showColumns;
    private string ColumnsId => $"{Id}-columns";

    protected override void OnParametersSet()
    {
        if (applied != Query)
        {
            pendingFilter?.Cancel();
            applied = Query;
            draft = Query.Search;
            openRow = null;
        }
        if (Loading || !string.IsNullOrEmpty(Error) || !Items.Any(item => RowKey(item) == openRow))
        {
            openRow = null;
        }
        if (!Loading)
        {
            knownPageCount = PageCount;
        }
        UpdateVisibleColumns();
    }

    private void ToggleColumns() => showColumns = !showColumns;

    private async Task HandleColumnsKeyAsync(KeyboardEventArgs args)
    {
        if (args.Key == "Escape" && showColumns)
        {
            showColumns = false;
            if (picker is not null)
            {
                await picker.FocusAsync();
            }
        }
    }

    private void SetColumn(WorkspaceGridColumn<TItem> column, bool shown)
    {
        if (!column.Hideable)
        {
            return;
        }

        if (shown)
        {
            hidden.Remove(column.Key);
        }
        else
        {
            hidden.Add(column.Key);
        }
        UpdateVisibleColumns();
    }

    private void UpdateVisibleColumns() =>
        visible = Columns.Where(column => !column.Hideable || !hidden.Contains(column.Key)).ToArray();

    private void HandleRowKey(KeyboardEventArgs args)
    {
        if (args.Key == "Escape")
        {
            openRow = null;
        }
    }

    private string? SortDirection(WorkspaceGridColumn<TItem> column) =>
        Query.SortKey != column.Key ? null : Query.Descending ? "descending" : "ascending";

    private Task SortAsync(string key) =>
        RequestAsync(Query with { SortKey = key, Descending = key == Query.SortKey && !Query.Descending, PageIndex = 1 });

    private Task ChangePageAsync(int page) => RequestAsync(Query with { PageIndex = page });

    private Task ChangeSizeAsync(int size) => RequestAsync(Query with { PageSize = size, PageIndex = 1 });

    private async Task HandleFilterAsync(string value)
    {
        draft = value;
        pendingFilter?.Cancel();
        using var delay = new CancellationTokenSource();
        pendingFilter = delay;
        try
        {
            await Task.Delay(300, delay.Token);
        }
        catch (OperationCanceledException) when (delay.IsCancellationRequested)
        {
            // A more recent keystroke, navigation or disposal owns the next request.
            return;
        }
        finally
        {
            if (ReferenceEquals(pendingFilter, delay))
            {
                pendingFilter = null;
            }
        }
        await RequestAsync(Query);
    }

    private Task HandleFilterKeyAsync(KeyboardEventArgs args)
    {
        if (args.Key == "Escape")
        {
            draft = string.Empty;
        }
        return args.Key is "Enter" or "Escape" ? RequestAsync(Query) : Task.CompletedTask;
    }

    private Task RefreshAsync() => draft.Trim() == Query.Search ? Refresh.InvokeAsync() : RequestAsync(Query);

    private Task RequestAsync(WorkspaceGridQuery next)
    {
        pendingFilter?.Cancel();
        var search = draft.Trim();
        if (search != Query.Search)
        {
            next = next with { Search = search, PageIndex = 1 };
        }
        return next == Query ? Task.CompletedTask : RequestChanged.InvokeAsync(next);
    }

    public void Dispose() => pendingFilter?.Cancel();
}
