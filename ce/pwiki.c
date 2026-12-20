#include <windows.h>
#include <commdlg.h>
#include "../core/archive.h"

#define RESULTS 12
#define PAGE_LINES 24
#define LINE_MAX 256
#define PAGE_HISTORY 64
#define HISTORY 16
#define TOOLBAR 24
#define ARTICLE_TOP (TOOLBAR + 6)
#define INDEX_TOP (TOOLBAR + 28)
#define FOOTER 18
#define MARGIN 8
#define SEARCH_STEP 16
#define APP_ICON 1
#define FIND_FIELD 100
#define FIRST_BUTTON 101

enum { BACK, PREV, NEXT, FIND, PACKS, OPEN, QUIT, BUTTON_COUNT };

static const struct {
    const WCHAR *label;
    int width;
} buttons[BUTTON_COUNT] = {
    {L"Back", 43}, {L"Prev", 40}, {L"Next", 42}, {L"Find", 42},
    {L"Packs", 51}, {L"Open", 47}, {L"X", 23}
};

typedef struct {
    HANDLE handle;
    DWORD position;
} CardFile;

typedef struct {
    PwChar title[PW_TITLE_MAX + 1];
} Result;

typedef struct {
    unsigned long offset;
    unsigned int column;
    unsigned int kind;
} TextPosition;

typedef struct {
    WCHAR text[LINE_MAX + 1];
    unsigned long offset, target;
    unsigned int kind;
    int height;
    BOOL first;
} Line;

typedef struct {
    unsigned long index;
    TextPosition position;
} Location;

typedef struct {
    PwRecord record;
    unsigned long offset;
    int length;
} TextReader;

static const WCHAR class_name[] = L"pWiki";
static const WCHAR *status = L"Press Ctrl+O to open a collection.";
static CardFile card = {INVALID_HANDLE_VALUE, 0};
static PwArchive archive;
static PwArticle article;
static PwChar query[PW_TITLE_MAX + 1];
static Result results[RESULTS];
static Line lines[PAGE_LINES];
static TextPosition page_history[PAGE_HISTORY];
static int page_history_start, page_history_count;
static Location history[HISTORY];
static Location location;
static unsigned long first_result;
static TextPosition next_page;
static int result_limit = 7, result_count, result_row, line_count, link_row;
static int history_count, history_start;
static BOOL reading;
static HWND edit, toolbar[BUTTON_COUNT];
static HFONT bold;
static int title_right;

static int read_card(void *context, unsigned long offset, unsigned char *data,
                     unsigned int size)
{
    CardFile *file;
    DWORD count;

    file = (CardFile *)context;
    if (file->position != offset &&
        SetFilePointer(file->handle, (LONG)offset, NULL, FILE_BEGIN) != offset) {
        file->position = 0xffffffffUL;
        return 0;
    }
    if (!ReadFile(file->handle, data, size, &count, NULL)) {
        file->position = 0xffffffffUL;
        return 0;
    }
    file->position = offset + count;
    return count == size;
}

static void search_results(void)
{
    PwArticle result;
    int i, j;

    result_count = 0;
    status = NULL;
    for (i = 0; i < result_limit && first_result + i < archive.search_count; ++i) {
        if (!pw_article(&archive, first_result + i, &result)) {
            status = L"Could not read the collection.";
            return;
        }
        if (!pw_matches(&result, query))
            break;
        for (j = 0; j <= PW_TITLE_MAX && result.title[j]; ++j)
            results[i].title[j] = result.title[j];
        results[i].title[j] = 0;
        ++result_count;
    }
    if (!result_count)
        status = L"No matching titles.";
}

static void search(void)
{
    GetWindowText(edit, (WCHAR *)query, PW_TITLE_MAX + 1);
    if (card.handle == INVALID_HANDLE_VALUE)
        return;
    result_row = 0;
    result_count = 0;
    if (!pw_prefix(&archive, query, &first_result)) {
        status = L"Could not read the collection.";
        return;
    }
    search_results();
}

static void choose_file(HWND window)
{
    static OPENFILENAME choice;
    static WCHAR selected[MAX_PATH];
    CardFile candidate;
    PwArchive opened;
    DWORD size;

    selected[0] = 0;
    choice.lStructSize = sizeof(choice);
    choice.hwndOwner = window;
    choice.lpstrFilter = L"pWiki collections\0*.pwk\0All files\0*.*\0";
    choice.lpstrFile = selected;
    choice.nMaxFile = MAX_PATH;
    choice.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST;
    if (!GetOpenFileName(&choice))
        return;

    candidate.handle = CreateFile(selected, GENERIC_READ, FILE_SHARE_READ, NULL,
                                  OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    candidate.position = 0;
    if (candidate.handle == INVALID_HANDLE_VALUE) {
        status = L"Could not open the collection.";
        return;
    }
    size = GetFileSize(candidate.handle, NULL);
    if (size >= 0x80000000UL || !pw_open(&opened, read_card, &candidate, size)) {
        CloseHandle(candidate.handle);
        status = L"Invalid or unsupported pWiki collection.";
        return;
    }
    if (card.handle != INVALID_HANDLE_VALUE)
        CloseHandle(card.handle);
    card = candidate;
    archive = opened;
    archive.context = &card;
    history_count = history_start = 0;
    reading = FALSE;
    SetWindowText(edit, L"");
    search();
}

static int indent(unsigned int kind)
{
    return kind == PW_LIST || kind == PW_LINK ? 18 : 0;
}

static BOOL read_text(TextReader *reader, unsigned long offset)
{
    if (reader->offset == offset)
        return TRUE;
    if (!pw_record(&archive, &article, offset, &reader->record))
        return FALSE;
    reader->offset = offset;
    reader->length = 0;
    while (reader->record.text[reader->length])
        ++reader->length;
    return TRUE;
}

static BOOL before(TextPosition left, TextPosition right)
{
    return left.offset < right.offset ||
           (left.offset == right.offset && left.column < right.column);
}

static BOOL wrap_line(HDC dc, int width, TextReader *reader,
                      TextPosition *position, Line *line)
{
    TextPosition scan = *position;
    TextPosition positions[LINE_MAX];
    TEXTMETRIC metrics;
    SIZE size;
    HGDIOBJ old_font = NULL;
    int length = 0, fit, split, i;
    BOOL split_word, space_seen;

    if (!read_text(reader, scan.offset))
        return FALSE;
    if (reader->record.kind != PW_CONTINUATION)
        scan.kind = reader->record.kind;
    line->offset = scan.offset;
    line->kind = scan.kind;
    line->first = !scan.column && reader->record.kind != PW_CONTINUATION;
    line->target = reader->record.target;

    for (;;) {
        if (scan.column == (unsigned int)reader->length) {
            space_seen = FALSE;
            for (i = 0; i < reader->length; ++i) {
                if (reader->record.text[i] == L' ')
                    space_seen = TRUE;
            }
            // A full record without spaces may end inside a word.
            split_word = reader->length == PW_TEXT_MAX && !space_seen;
            scan.offset = reader->record.next;
            scan.column = 0;
            if (scan.offset == article.end)
                break;
            if (!read_text(reader, scan.offset))
                return FALSE;
            if (reader->record.kind != PW_CONTINUATION)
                break;
            if (!split_word && length && length < LINE_MAX) {
                positions[length] = scan;
                line->text[length++] = L' ';
            }
        }
        if (length == LINE_MAX)
            break;
        positions[length] = scan;
        line->text[length++] = reader->record.text[scan.column++];
    }

    if (line->kind == PW_HEADING && bold)
        old_font = SelectObject(dc, bold);
    fit = 0;
    if (width <= indent(line->kind) ||
        !GetTextExtentExPoint(dc, line->text, length, width - indent(line->kind),
                              &fit, NULL, &size) ||
        !GetTextMetrics(dc, &metrics)) {
        if (old_font)
            SelectObject(dc, old_font);
        return FALSE;
    }
    if (old_font)
        SelectObject(dc, old_font);
    line->height = metrics.tmHeight + metrics.tmExternalLeading;
    if (line->first && line->kind == PW_HEADING)
        line->height += 5;
    else if (line->first && line->kind == PW_PARAGRAPH && line->offset != article.start)
        line->height += 4;

    if (fit < length) {
        // Keep each word together when it fits on an empty line.
        for (split = fit; split > 0 && line->text[split] != L' '; --split)
            ;
        if (split)
            fit = split;
        if (!fit)
            fit = 1;
        for (i = fit; i < length && line->text[i] == L' '; ++i)
            ;
        *position = i < length ? positions[i] : scan;
    } else {
        *position = scan;
    }
    while (fit && line->text[fit - 1] == L' ')
        --fit;
    line->text[fit] = 0;
    return TRUE;
}

static BOOL layout_page(HDC dc, const RECT *area, TextPosition start,
                        TextPosition *end, BOOL show)
{
    TextReader reader;
    Line line;
    TextPosition position = start;
    int count, used = 0;
    int available = area->bottom - ARTICLE_TOP - FOOTER;

    reader.offset = 0;
    if (show) {
        line_count = 0;
        link_row = -1;
    }
    for (count = 0; count < PAGE_LINES && position.offset < article.end; ++count) {
        start = position;
        if (!wrap_line(dc, area->right - 2 * MARGIN, &reader, &position, &line)) {
            *end = position;
            return FALSE;
        }
        if (count && used + line.height > available) {
            position = start;
            break;
        }
        if (show) {
            lines[count] = line;
            ++line_count;
            if (link_row < 0 && line.kind == PW_LINK)
                link_row = count;
        }
        used += line.height;
    }
    *end = position;
    return TRUE;
}

static void load_page(HWND window)
{
    HDC dc;
    RECT area;

    status = NULL;
    dc = GetDC(window);
    if (!dc) {
        status = L"Could not display this page.";
        line_count = 0;
        link_row = -1;
        next_page.offset = article.end;
        return;
    }
    GetClientRect(window, &area);
    if (!layout_page(dc, &area, location.position, &next_page, TRUE)) {
        status = L"Could not read this article.";
        next_page.offset = article.end;
    }
    ReleaseDC(window, dc);
}

static void remember_page(TextPosition position)
{
    int slot = (page_history_start + page_history_count) & (PAGE_HISTORY - 1);

    page_history[slot] = position;
    if (page_history_count == PAGE_HISTORY)
        page_history_start = (page_history_start + 1) & (PAGE_HISTORY - 1);
    else
        ++page_history_count;
}

static void previous_page(HWND window)
{
    HDC dc;
    RECT area;
    TextPosition position, end;
    int slot;

    if (page_history_count) {
        --page_history_count;
        slot = (page_history_start + page_history_count) & (PAGE_HISTORY - 1);
        location.position = page_history[slot];
        load_page(window);
        return;
    }
    position.offset = article.start;
    position.column = position.kind = 0;
    if (!before(position, location.position))
        return;
    dc = GetDC(window);
    if (!dc)
        return;
    GetClientRect(window, &area);
    for (;;) {
        if (!layout_page(dc, &area, position, &end, FALSE)) {
            page_history_start = page_history_count = 0;
            status = L"Could not read the preceding page.";
            ReleaseDC(window, dc);
            return;
        }
        if (!before(end, location.position))
            break;
        remember_page(position);
        position = end;
    }
    ReleaseDC(window, dc);
    location.position = position;
    load_page(window);
}

static void open_article(HWND window, unsigned long index, const TextPosition *position)
{
    PwArticle chosen;
    int slot;

    if (!pw_article(&archive, index, &chosen)) {
        status = L"Could not open this article.";
        return;
    }
    if (reading && !position) {
        slot = (history_start + history_count) & (HISTORY - 1);
        history[slot] = location;
        if (history_count == HISTORY)
            history_start = (history_start + 1) & (HISTORY - 1);
        else
            ++history_count;
    }
    article = chosen;
    location.index = index;
    if (position) {
        location.position = *position;
    } else {
        location.position.offset = chosen.start;
        location.position.column = location.position.kind = 0;
    }
    page_history_start = page_history_count = 0;
    reading = TRUE;
    load_page(window);
}

static void show_index(void)
{
    reading = FALSE;
    history_count = history_start = 0;
    search_results();
}

static void back(HWND window)
{
    Location previous;

    if (history_count) {
        --history_count;
        previous = history[(history_start + history_count) & (HISTORY - 1)];
        open_article(window, previous.index, &previous.position);
    } else {
        show_index();
    }
}

static void select_link(int direction)
{
    int candidate, steps;

    if (link_row < 0)
        return;
    candidate = link_row;
    for (steps = 0; steps < line_count; ++steps) {
        candidate += direction;
        if (candidate < 0)
            candidate = line_count - 1;
        else if (candidate >= line_count)
            candidate = 0;
        if (lines[candidate].kind == PW_LINK &&
            lines[candidate].offset != lines[link_row].offset) {
            link_row = candidate;
            return;
        }
    }
}

static void follow_link(HWND window, int row)
{
    unsigned long target = lines[row].target;

    link_row = row;
    if (target != PW_NO_LINK)
        open_article(window, target, 0);
    else
        status = L"This article is missing from the card.";
}

static void article_key(HWND window, WPARAM key)
{
    switch (key) {
    case VK_UP:
    case VK_PRIOR:
        previous_page(window);
        break;
    case VK_DOWN:
    case VK_NEXT:
        if (next_page.offset < article.end) {
            remember_page(location.position);
            location.position = next_page;
            load_page(window);
        }
        break;
    case VK_HOME:
        location.position.offset = article.start;
        location.position.column = location.position.kind = 0;
        page_history_start = page_history_count = 0;
        load_page(window);
        break;
    case VK_TAB:
        select_link(GetKeyState(VK_SHIFT) < 0 ? -1 : 1);
        break;
    case VK_RETURN:
        if (link_row >= 0)
            follow_link(window, link_row);
        break;
    case VK_ESCAPE:
    case VK_LEFT:
    case VK_BACK:
        back(window);
        break;
    }
}

static void search_key(HWND window, WPARAM key)
{
    unsigned long previous;

    switch (key) {
    case VK_UP:
        if (result_row > 0)
            --result_row;
        else if (first_result) {
            previous = first_result;
            if (pw_prefix(&archive, query, &previous) && previous < first_result) {
                --first_result;
                search_results();
            }
        }
        break;
    case VK_DOWN:
        if (result_row + 1 < result_count)
            ++result_row;
        else if (result_count == result_limit && first_result + result_count < archive.search_count) {
            ++first_result;
            search_results();
            if (result_count <= result_row) {
                --first_result;
                search_results();
            }
        }
        break;
    case VK_RETURN:
        if (result_row >= 0 && result_row < result_count)
            open_article(window, first_result + result_row, 0);
        break;
    case VK_ESCAPE:
        SetWindowText(edit, L"");
        break;
    }
}

static BOOL has_packs(void)
{
    return archive.search_count < archive.count;
}

static void layout_controls(HWND window)
{
    RECT area;
    int i, width;
    BOOL visible;

    GetClientRect(window, &area);
    title_right = area.right - 2;
    for (i = BUTTON_COUNT - 1; i >= 0; --i) {
        visible = i >= OPEN || (i == PACKS ? has_packs() : reading);
        if (visible) {
            width = buttons[i].width;
            title_right -= width;
            MoveWindow(toolbar[i], title_right, 1, width - 2, TOOLBAR - 3, TRUE);
        }
        ShowWindow(toolbar[i], visible ? SW_SHOWNA : SW_HIDE);
    }
    MoveWindow(edit, 76, TOOLBAR + 4, area.right - 76 - MARGIN, 20, TRUE);
    ShowWindow(edit, !reading && card.handle != INVALID_HANDLE_VALUE ? SW_SHOWNA : SW_HIDE);
}

static void refresh(HWND window)
{
    if (reading) {
        EnableWindow(toolbar[PREV], location.position.offset > article.start || location.position.column);
        EnableWindow(toolbar[NEXT], next_page.offset < article.end);
    }
    InvalidateRect(window, NULL, TRUE);
}

static void focus_reader(HWND window)
{
    SetFocus(reading || card.handle == INVALID_HANDLE_VALUE ? window : edit);
}

static void draw_line(HDC dc, const WCHAR *text, RECT *line)
{
    DrawText(dc, text, -1, line, DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX);
}

static void draw_band(HDC dc, const WCHAR *text, RECT *band, int background, int foreground)
{
    FillRect(dc, band, GetSysColorBrush(background));
    SetTextColor(dc, GetSysColor(foreground));
    band->left += MARGIN;
    band->right -= MARGIN;
    draw_line(dc, text, band);
    SetTextColor(dc, GetSysColor(COLOR_WINDOWTEXT));
}

static void draw_article(HDC dc, const RECT *area, int bottom)
{
    RECT rect;
    int i, y;
    const Line *line;
    HGDIOBJ old_font;

    y = ARTICLE_TOP;
    for (i = 0; i < line_count && y < bottom; ++i) {
        line = &lines[i];
        rect.left = MARGIN;
        rect.right = area->right - MARGIN;
        rect.top = y;
        y += line->height;
        rect.bottom = y < bottom ? y : bottom;
        if (link_row >= 0 && line->offset == lines[link_row].offset) {
            FillRect(dc, &rect, GetSysColorBrush(COLOR_HIGHLIGHT));
            SetTextColor(dc, GetSysColor(COLOR_HIGHLIGHTTEXT));
        }
        if (line->first && line->kind == PW_LINK)
            draw_line(dc, L">", &rect);
        else if (line->first && line->kind == PW_LIST)
            draw_line(dc, L"-", &rect);
        rect.left += indent(line->kind);
        old_font = line->kind == PW_HEADING && bold ? SelectObject(dc, bold) : NULL;
        draw_line(dc, line->text, &rect);
        if (old_font)
            SelectObject(dc, old_font);
        SetTextColor(dc, GetSysColor(COLOR_WINDOWTEXT));
    }
}

static void draw_screen(HWND window, HDC dc)
{
    RECT area, line;
    int i;
    HGDIOBJ old_font;
    const WCHAR *hint;

    GetClientRect(window, &area);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, GetSysColor(COLOR_WINDOWTEXT));
    SetRect(&line, 0, 0, area.right, TOOLBAR);
    FillRect(dc, &line, GetSysColorBrush(COLOR_BTNFACE));
    SetRect(&line, 0, TOOLBAR - 1, area.right, TOOLBAR);
    FillRect(dc, &line, GetSysColorBrush(COLOR_BTNSHADOW));
    SetRect(&line, MARGIN, 0, title_right - MARGIN, TOOLBAR - 1);
    old_font = bold ? SelectObject(dc, bold) : NULL;
    draw_line(dc, reading ? (const WCHAR *)article.title : class_name, &line);
    if (old_font)
        SelectObject(dc, old_font);

    hint = L"Ctrl+O  Open";
    if (reading) {
        draw_article(dc, &area, area.bottom - FOOTER);
        hint = L"Up/Down  Page    Tab  Link    Enter  Open    Esc  Back";
    } else if (card.handle != INVALID_HANDLE_VALUE) {
        SetRect(&line, MARGIN, TOOLBAR + 4, 76, TOOLBAR + 24);
        draw_line(dc, L"Find title", &line);
        for (i = 0; i < result_count; ++i) {
            SetRect(&line, MARGIN, INDEX_TOP + i * SEARCH_STEP, area.right - MARGIN,
                    INDEX_TOP + (i + 1) * SEARCH_STEP);
            if (i == result_row) {
                draw_band(dc, (const WCHAR *)results[i].title, &line,
                          COLOR_HIGHLIGHT, COLOR_HIGHLIGHTTEXT);
            } else {
                line.left += MARGIN;
                draw_line(dc, (const WCHAR *)results[i].title, &line);
            }
        }
        hint = has_packs() ? L"Up/Down  Select    Enter  Read    Ctrl+P  Packs"
                           : L"Up/Down  Select    Enter  Read";
    }

    SetRect(&line, 0, area.bottom - FOOTER, area.right, area.bottom);
    draw_band(dc, status ? status : hint, &line, COLOR_BTNFACE, COLOR_BTNTEXT);
}

static void tap_reader(HWND window, int x, int y)
{
    RECT area;
    int i, bottom, row;

    GetClientRect(window, &area);
    if (x < MARGIN || x >= area.right - MARGIN || y < TOOLBAR || y >= area.bottom - FOOTER)
        return;
    if (!reading) {
        if (y < INDEX_TOP)
            return;
        row = (y - INDEX_TOP) / SEARCH_STEP;
        if (row < result_count) {
            result_row = row;
            open_article(window, first_result + row, 0);
        }
        return;
    }

    if (y < ARTICLE_TOP)
        return;
    bottom = ARTICLE_TOP;
    for (i = 0; i < line_count; ++i) {
        bottom += lines[i].height;
        if (y < bottom) {
            if (lines[i].kind == PW_LINK)
                follow_link(window, i);
            break;
        }
    }
}

static void run_command(HWND window, int command)
{
    switch (command) {
    case BACK:
        back(window);
        break;
    case PREV:
        article_key(window, VK_PRIOR);
        break;
    case NEXT:
        article_key(window, VK_NEXT);
        break;
    case FIND:
        show_index();
        break;
    case PACKS:
        open_article(window, archive.search_count, 0);
        break;
    case OPEN:
        choose_file(window);
        break;
    case QUIT:
        SendMessage(window, WM_CLOSE, 0, 0);
        return;
    }
    layout_controls(window);
    focus_reader(window);
    refresh(window);
}

static LRESULT CALLBACK window_proc(HWND window, UINT message, WPARAM key, LPARAM value)
{
    PAINTSTRUCT paint;
    RECT area;
    HDC dc;
    BOOL was_reading;
    int command;

    switch (message) {
    case WM_SETFOCUS:
        if (edit && !reading && card.handle != INVALID_HANDLE_VALUE)
            SetFocus(edit);
        return 0;
    case WM_SIZE:
        if (!edit || key == SIZE_MINIMIZED)
            return 0;
        GetClientRect(window, &area);
        result_limit = (area.bottom - FOOTER - INDEX_TOP) / SEARCH_STEP;
        if (result_limit < 1)
            result_limit = 1;
        if (result_limit > RESULTS)
            result_limit = RESULTS;
        if (result_row >= result_limit)
            result_row = result_limit - 1;
        if (reading) {
            page_history_start = page_history_count = 0;
            load_page(window);
        } else if (card.handle != INVALID_HANDLE_VALUE)
            search_results();
        layout_controls(window);
        refresh(window);
        return 0;
    case WM_COMMAND:
        command = LOWORD(key) - FIRST_BUTTON;
        if (LOWORD(key) == FIND_FIELD && HIWORD(key) == EN_CHANGE) {
            search();
            refresh(window);
        } else if (command >= 0 && command < BUTTON_COUNT && HIWORD(key) == BN_CLICKED &&
                   (HWND)value == toolbar[command]) {
            run_command(window, command);
        }
        return 0;
    case WM_KEYDOWN:
        if (GetKeyState(VK_CONTROL) < 0) {
            if (key == 'O')
                run_command(window, OPEN);
            else if (key == 'P' && has_packs())
                run_command(window, PACKS);
            else if (key == 'F' && reading)
                run_command(window, FIND);
            return 0;
        }
        was_reading = reading;
        if (!reading && key == VK_ESCAPE && !query[0]) {
            run_command(window, QUIT);
            return 0;
        }
        if (reading)
            article_key(window, key);
        else if (card.handle != INVALID_HANDLE_VALUE)
            search_key(window, key);
        if (was_reading != reading) {
            layout_controls(window);
            focus_reader(window);
        }
        refresh(window);
        return 0;
    case WM_LBUTTONDOWN:
        was_reading = reading;
        tap_reader(window, (short)LOWORD(value), (short)HIWORD(value));
        if (was_reading != reading)
            layout_controls(window);
        focus_reader(window);
        refresh(window);
        return 0;
    case WM_CHAR:
        return 0;
    case WM_PAINT:
        dc = BeginPaint(window, &paint);
        draw_screen(window, dc);
        EndPaint(window, &paint);
        return 0;
    case WM_DESTROY:
        if (card.handle != INVALID_HANDLE_VALUE)
            CloseHandle(card.handle);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(window, message, key, value);
}

static BOOL create_controls(HWND window, HINSTANCE instance)
{
    int i;

    for (i = 0; i < BUTTON_COUNT; ++i) {
        toolbar[i] = CreateWindow(L"BUTTON", buttons[i].label, WS_CHILD | BS_PUSHBUTTON,
                                  0, 0, 0, 0, window, (HMENU)(FIRST_BUTTON + i), instance, NULL);
        if (!toolbar[i])
            return FALSE;
    }
    edit = CreateWindow(L"EDIT", L"", WS_CHILD | WS_BORDER | ES_AUTOHSCROLL,
                        0, 0, 0, 0, window, (HMENU)FIND_FIELD, instance, NULL);
    if (!edit)
        return FALSE;
    SendMessage(edit, EM_LIMITTEXT, PW_TITLE_MAX, 0);
    SendMessage(window, WM_SIZE, 0, 0);
    return TRUE;
}

static BOOL edit_shortcut(const MSG *message)
{
    if (message->hwnd != edit || message->message != WM_KEYDOWN)
        return FALSE;
    switch (message->wParam) {
    case VK_UP:
    case VK_DOWN:
    case VK_RETURN:
    case VK_ESCAPE:
        return TRUE;
    case 'O':
    case 'P':
        return GetKeyState(VK_CONTROL) < 0;
    }
    return FALSE;
}

int WINAPI WinMain(HINSTANCE instance, HINSTANCE previous, LPWSTR command, int show)
{
    static WNDCLASS window_class;
    static LOGFONT font;
    HICON small_icon;
    RECT area;
    HWND window;
    MSG message;
    int result;

    (void)previous;
    (void)command;
    window_class.lpfnWndProc = window_proc;
    window_class.hInstance = instance;
    window_class.hIcon = LoadIcon(instance, MAKEINTRESOURCE(APP_ICON));
    window_class.hCursor = LoadCursor(NULL, IDC_ARROW);
    window_class.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    window_class.lpszClassName = class_name;
    if (!RegisterClass(&window_class))
        return 1;

    if (!SystemParametersInfo(SPI_GETWORKAREA, 0, &area, 0)) {
        area.left = area.top = 0;
        area.right = GetSystemMetrics(SM_CXSCREEN);
        area.bottom = GetSystemMetrics(SM_CYSCREEN);
    }
    window = CreateWindowEx(WS_EX_NODRAG, class_name, L"pWiki", WS_BORDER | WS_SYSMENU | WS_CLIPCHILDREN,
                            area.left, area.top, area.right - area.left, area.bottom - area.top,
                            NULL, NULL, instance, NULL);
    if (!window)
        return 1;
    if (!create_controls(window, instance))
        return 1;
    if (GetObject(GetStockObject(SYSTEM_FONT), sizeof(font), &font)) {
        font.lfWeight = FW_BOLD;
        bold = CreateFontIndirect(&font);
    }
    small_icon = (HICON)LoadImage(instance, MAKEINTRESOURCE(APP_ICON), IMAGE_ICON, 16, 16, 0);
    if (small_icon)
        SendMessage(window, WM_SETICON, ICON_SMALL, (LPARAM)small_icon);
    ShowWindow(window, show);
    focus_reader(window);
    UpdateWindow(window);
    while ((result = GetMessage(&message, NULL, 0, 0)) > 0) {
        if (edit_shortcut(&message)) {
            SendMessage(window, WM_KEYDOWN, message.wParam, message.lParam);
        } else {
            TranslateMessage(&message);
            DispatchMessage(&message);
        }
    }
    if (small_icon)
        DestroyIcon(small_icon);
    if (bold)
        DeleteObject(bold);
    return result < 0 ? 1 : (int)message.wParam;
}
