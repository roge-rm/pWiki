#include <PalmOS.h>
#include <VFSMgr.h>

#include "archive.h"
#include "resources.h"

#define MARGIN 4
#define BODY_TOP 16
#define BUTTON_OFFSET 20
/* Room the four buttons take when they share the heading row. */
#define BUTTON_GROUP 160
#define LINE_CAPACITY 256
#define PAGE_LINES 24
#define HISTORY 16
#define PAGE_HISTORY 32

/* The input area calls are optional on a Palm OS 4 build. */
#define sysTrapPinsDispatch 0xA470
#define PINS_TRAP(sel) _SYSTEM_API(_CALL_WITH_SELECTOR)(_SYSTEM_TABLE, sysTrapPinsDispatch, sel)
#define pinCreator 'pins'
#define pinFtrAPIVersion 1
#define pinAPIVersion1_1 0x01103000UL
#define frmDIAPolicyCustom 1
#define pinInputTriggerEnabled 0
#define pinInputAreaUser 5
#define winDisplayChangedEvent 0x4101
#define vchrRockerUp 0x0132
#define vchrRockerDown 0x0133
#define vchrRockerLeft 0x0134
#define vchrRockerRight 0x0135
#define vchrRockerCenter 0x0136

/* The Dana puts its keyboard scan code and modifiers in keyCode. */
#define danaKeyboardFeature 10
#define danaVirtualKey 0x2000
#define danaFnModifier 0x2000
#define danaCtrlModifier 0x0200
#define danaShiftModifiers 0x1800
#define danaKeyUp 0x4b
#define danaKeyDown 0x0d
#define danaKeyLeft 0x49
#define danaKeyRight 0x4a
#define danaKeyEnter 0x40
#define danaKeyEscape 0x48
#define danaKeyTab 0x06
#define danaKeyF 0x19
#define danaKeyO 0x1d
#define danaKeyP 0x1e

#define pinInputAreaOpen 0
#define pinInputAreaClosed 1

Err PINSetInputAreaState(UInt16 state) PINS_TRAP(0);
UInt16 PINGetInputAreaState(void) PINS_TRAP(1);
Err PINSetInputTriggerState(UInt16 state) PINS_TRAP(2);
Err WinSetConstraintsSize(WinHandle window, Coord min_height, Coord preferred_height,
                         Coord max_height, Coord min_width, Coord preferred_width,
                         Coord max_width) PINS_TRAP(13);
Err FrmSetDIAPolicyAttr(FormPtr form, UInt16 policy) PINS_TRAP(14);

typedef struct {
    FileRef file;
    DmOpenRef database;
    UInt32 offset;
    UInt16 volume;
} Card;

typedef struct {
    UInt32 offset;
    UInt16 column;
    UInt16 kind;
} Position;

typedef struct {
    UInt32 index;
    Position position;
} Location;

typedef struct {
    UInt32 offset;
    PwRecord record;
    UInt16 length;
    Boolean split_word;
} TextReader;

typedef struct {
    Char text[LINE_CAPACITY + 1];
    Coord y, height;
    UInt32 target;
    UInt16 kind, length;
    Boolean first;
} Line;

static Card card;
static PwArchive archive;
static PwArticle article;
static FormPtr form;
static FieldPtr find;
static Coord width, height, index_height;
static UInt16 index_limit, result_count, selection, line_count;
static UInt16 history_count, history_first, page_count, page_first;
static UInt32 first_match, first_result;
static PwChar query[PW_TITLE_MAX + 1];
static Char results[PAGE_LINES][PW_TITLE_MAX + 1];
static Boolean reading, dia, vfs, dana_keyboard;
/* Set while pWiki has closed the input area and still has to reopen it. */
static Boolean input_closed;
static Int16 selected_link = -1;
static const Char *status;
static Location location, history[HISTORY];
static Position next_page, page_history[PAGE_HISTORY];
static Line lines[PAGE_LINES];

static Boolean collection_open(void)
{
    return card.file || card.database;
}

/* Short wide screens, like the Dana's, keep the buttons beside the heading. */
static Boolean wide(void)
{
    return width >= 320 && height <= 160;
}

static Coord heading_right(void)
{
    return wide() ? width - BUTTON_GROUP : width;
}

/* First line below the list or article. Button frames need two pixels. */
static Coord body_bottom(void)
{
    return wide() ? height : height - BUTTON_OFFSET - 2;
}

static void close_input(void)
{
    if (dia && PINGetInputAreaState() == pinInputAreaOpen) {
        PINSetInputAreaState(pinInputAreaClosed);
        input_closed = true;
    }
}

static void restore_input(void)
{
    if (input_closed) {
        input_closed = false;
        PINSetInputAreaState(pinInputAreaOpen);
    }
}

static void close_collection(void)
{
    if (card.file)
        VFSFileClose(card.file);
    if (card.database)
        DmCloseDatabase(card.database);
    card.file = 0;
    card.database = NULL;
}

/* A title or article can cross a database record boundary. */
#define RECORD_BYTES 32768UL

static int read_internal(void *context, unsigned long offset, unsigned char *data,
                         unsigned int size)
{
    DmOpenRef database = (DmOpenRef)context;
    MemHandle record;
    const UInt8 *bytes;
    UInt32 start, count;

    while (size) {
        start = offset % RECORD_BYTES;
        count = RECORD_BYTES - start;
        if (count > size)
            count = size;
        record = DmQueryRecord(database, (UInt16)(offset / RECORD_BYTES));
        if (!record || MemHandleSize(record) < start + count)
            return 0;
        bytes = MemHandleLock(record);
        if (!bytes)
            return 0;
        MemMove(data, bytes + start, count);
        MemHandleUnlock(record);
        data += count;
        offset += count;
        size -= count;
    }
    return 1;
}

static Boolean open_internal(LocalID id)
{
    UInt32 type, creator, size;
    UInt16 attributes, count, i;
    MemHandle record;

    if (DmDatabaseInfo(0, id, NULL, &attributes, NULL, NULL, NULL, NULL, NULL,
                       NULL, NULL, &type, &creator) != errNone ||
        (attributes & dmHdrAttrResDB) || type != 'PWIK' || creator != 'pWik')
        return false;
    card.database = DmOpenDatabase(0, id, dmModeReadOnly);
    if (!card.database)
        return false;
    count = DmNumRecords(card.database);
    for (i = 0; i < count; ++i) {
        record = DmQueryRecord(card.database, i);
        if (!record)
            break;
        size = MemHandleSize(record);
        if (!size || size > RECORD_BYTES)
            break;
        if (i == count - 1 &&
            pw_open(&archive, read_internal, card.database, i * RECORD_BYTES + size))
            return true;
        if (size != RECORD_BYTES)
            break;
    }
    close_collection();
    return false;
}

static int read_card(void *context, unsigned long offset, unsigned char *data,
                     unsigned int size)
{
    Card *source = (Card *)context;
    UInt32 count = 0;
    Err error;

    if (source->offset != offset &&
        VFSFileSeek(source->file, vfsOriginBeginning, (Int32)offset) != errNone) {
        source->offset = 0xffffffffUL;
        return 0;
    }
    error = VFSFileRead(source->file, size, data, &count);
    if ((error != errNone && error != vfsErrFileEOF) || count != size) {
        source->offset = 0xffffffffUL;
        return 0;
    }
    source->offset = offset + count;
    return 1;
}

static Char glyph(PwChar chr)
{
    if ((chr >= 32 && chr <= 126) || (chr >= 161 && chr <= 255))
        return (Char)chr;
    switch (chr) {
    case 0xa0:
        return ' ';
    case 0x2010:
    case 0x2011:
    case 0x2013:
    case 0x2014:
    case 0x2212:
        return '-';
    case 0x2018:
    case 0x2019:
        return 39;
    case 0x201c:
    case 0x201d:
        return '"';
    default:
        return '?';
    }
}

static void copy_title(Char *out, const PwChar *title)
{
    while (*title)
        *out++ = glyph(*title++);
    *out = 0;
}

static void load_results(void)
{
    PwArticle match;

    result_count = 0;
    status = NULL;
    while (result_count < index_limit && first_result + result_count < archive.search_count) {
        if (!pw_article(&archive, first_result + result_count, &match)) {
            status = "Could not read the collection.";
            break;
        }
        if (!pw_matches(&match, query))
            break;
        copy_title(results[result_count++], match.title);
    }
    if (selection >= result_count)
        selection = result_count ? result_count - 1 : 0;
    if (!status && !result_count)
        status = "No matching titles.";
}

static void start_search(void)
{
    result_count = selection = 0;
    if (!pw_prefix(&archive, query, &first_match)) {
        status = "Could not read the collection.";
        return;
    }
    first_result = first_match;
    load_results();
}

static Boolean update_query(void)
{
    const Char *text;
    UInt16 length, i;
    Boolean changed = false;

    if (!collection_open() || reading)
        return false;
    text = FldGetTextPtr(find);
    length = FldGetTextLength(find);
    if (length > PW_TITLE_MAX)
        length = PW_TITLE_MAX;
    for (i = 0; i < length; ++i) {
        if (query[i] != (UInt8)text[i])
            changed = true;
        query[i] = (UInt8)text[i];
    }
    if (query[length])
        changed = true;
    query[length] = 0;
    if (changed)
        start_search();
    return changed;
}

static void open_card(void)
{
    static const Char * const paths[] = {
        "/Wikipedia.pwk", "/PALM/Programs/pWiki/Wikipedia.pwk", "/sample.pwk"
    };
    UInt32 iterator = vfsIteratorStart, size;
    UInt16 volume, i;
    Boolean card_found = false, invalid = false;
    LocalID id;

    close_collection();
    restore_input();
    reading = false;
    history_count = result_count = 0;
    while (vfs && iterator != vfsIteratorStop && VFSVolumeEnumerate(&volume, &iterator) == errNone) {
        card_found = true;
        for (i = 0; i < sizeof(paths) / sizeof(paths[0]); ++i) {
            if (VFSFileOpen(volume, paths[i], vfsModeRead, &card.file) != errNone) {
                card.file = 0;
                continue;
            }
            card.offset = 0;
            if (VFSFileSize(card.file, &size) == errNone && size < 0x80000000UL &&
                pw_open(&archive, read_card, &card, size)) {
                card.volume = volume;
                start_search();
                return;
            }
            invalid = true;
            VFSFileClose(card.file);
            card.file = 0;
        }
    }
    if (invalid) {
        status = "Invalid pWiki card file.";
        return;
    }
    id = DmFindDatabase(0, "pWiki Wikipedia");
    if (id) {
        if (open_internal(id))
            start_search();
        else
            status = "Cannot open Wikipedia.pdb.";
        return;
    }
    status = !vfs ? "Install Wikipedia.pdb." :
             card_found ? "Put Wikipedia.pwk on the card." : "Insert card or use Wikipedia.pdb.";
}

static Boolean text_record(TextReader *reader, UInt32 offset)
{
    UInt16 n;
    Boolean space = false;

    if (reader->offset == offset)
        return true;
    if (!pw_record(&archive, &article, offset, &reader->record))
        return false;
    for (n = 0; reader->record.text[n]; ++n) {
        if (reader->record.text[n] == ' ')
            space = true;
    }
    reader->offset = offset;
    reader->length = n;
    reader->split_word = n == PW_TEXT_MAX && !space;
    return true;
}

static Coord inset(UInt16 kind)
{
    return kind == PW_LINK || kind == PW_LIST ? 9 : 0;
}

static Boolean wrap_line(TextReader *reader, Position *position, Line *line)
{
    Position cursor = *position, last_break;
    Coord available, used = 0, pixels;
    UInt16 count = 0, break_at = 0;
    Char letter;
    Boolean split_word;
    FontID prior;

    if (!text_record(reader, cursor.offset))
        return false;
    if (reader->record.kind != PW_CONTINUATION)
        cursor.kind = reader->record.kind;
    line->kind = cursor.kind;
    line->target = reader->record.target;
    line->first = !cursor.column && reader->record.kind != PW_CONTINUATION;
    available = width - 2 * MARGIN - inset(line->kind);
    prior = FntSetFont(line->kind == PW_HEADING ? boldFont : stdFont);
    line->height = FntLineHeight();

    for (;;) {
        if (cursor.column == reader->length) {
            split_word = reader->split_word;
            cursor.offset = reader->record.next;
            cursor.column = 0;
            if (cursor.offset >= article.end)
                break;
            if (!text_record(reader, cursor.offset)) {
                FntSetFont(prior);
                return false;
            }
            if (reader->record.kind != PW_CONTINUATION)
                break;
            // A full record without spaces can end inside a word.
            if (!split_word && count) {
                pixels = FntCharWidth(' ');
                if (count == LINE_CAPACITY || used + pixels > available)
                    break;
                break_at = count;
                last_break = cursor;
                line->text[count++] = ' ';
                used += pixels;
            }
        }
        if (count == LINE_CAPACITY)
            break;
        letter = glyph(reader->record.text[cursor.column]);
        pixels = FntCharWidth(letter);
        if (count && used + pixels > available) {
            if (letter != ' ' && break_at) {
                count = break_at;
                cursor = last_break;
            }
            break;
        }
        ++cursor.column;
        if (letter != ' ' || count) {
            if (letter == ' ') {
                break_at = count;
                last_break = cursor;
            }
            line->text[count++] = letter;
            used += pixels;
        }
    }
    FntSetFont(prior);

    while (count && line->text[count - 1] == ' ')
        --count;
    line->text[count] = 0;
    line->length = count;
    *position = cursor;
    return true;
}

static Boolean before(Position left, Position right)
{
    return left.offset < right.offset ||
           (left.offset == right.offset && left.column < right.column);
}

static Position article_start(void)
{
    Position start;
    start.offset = article.start;
    start.column = start.kind = 0;
    return start;
}

static Boolean layout_page(Position start, Position *end, Boolean display)
{
    TextReader reader;
    Position position = start;
    Line line;
    Coord y = BODY_TOP, gap;
    UInt16 rows = 0;

    reader.offset = 0;
    if (display)
        line_count = 0;
    while (rows < PAGE_LINES && position.offset < article.end) {
        start = position;
        if (!wrap_line(&reader, &position, &line) || !before(start, position))
            return false;
        gap = 0;
        if (rows && line.first) {
            if (line.kind == PW_HEADING)
                gap = 3;
            else if (line.kind == PW_PARAGRAPH)
                gap = 2;
        }
        if (rows && y + gap + line.height > body_bottom()) {
            position = start;
            break;
        }
        y += gap;
        line.y = y;
        if (display)
            lines[line_count++] = line;
        y += line.height;
        ++rows;
    }
    *end = position;
    return true;
}

static void load_page(void)
{
    status = NULL;
    selected_link = -1;
    if (!layout_page(location.position, &next_page, true)) {
        next_page.offset = article.end;
        status = "Could not read this article.";
    }
}

static void remember_page(Position position)
{
    UInt16 slot = (page_first + page_count) & (PAGE_HISTORY - 1);

    page_history[slot] = position;
    if (page_count < PAGE_HISTORY)
        ++page_count;
    else
        page_first = (page_first + 1) & (PAGE_HISTORY - 1);
}

static void change_page(Boolean forward)
{
    Position start, end;

    if (forward) {
        if (next_page.offset >= article.end)
            return;
        remember_page(location.position);
        location.position = next_page;
    } else if (page_count) {
        --page_count;
        location.position = page_history[(page_first + page_count) & (PAGE_HISTORY - 1)];
    } else {
        start = article_start();
        if (!before(start, location.position))
            return;
        while (true) {
            if (!layout_page(start, &end, false)) {
                page_first = page_count = 0;
                status = "Could not read the previous page.";
                return;
            }
            if (!before(end, location.position))
                break;
            remember_page(start);
            start = end;
        }
        location.position = start;
    }
    load_page();
}

static void open_article(UInt32 index, const Position *position)
{
    PwArticle chosen;
    UInt16 slot;

    if (!pw_article(&archive, index, &chosen)) {
        status = "Could not open this article.";
        return;
    }
    if (reading && !position) {
        slot = (history_first + history_count) & (HISTORY - 1);
        history[slot] = location;
        if (history_count < HISTORY)
            ++history_count;
        else
            history_first = (history_first + 1) & (HISTORY - 1);
    }
    if (!reading)
        close_input();
    article = chosen;
    location.index = index;
    location.position = position ? *position : article_start();
    page_count = page_first = 0;
    reading = true;
    load_page();
}

static void return_to_index(void)
{
    reading = false;
    history_count = 0;
    restore_input();
    load_results();
}

static void back(void)
{
    Location prior;

    if (!history_count) {
        return_to_index();
        return;
    }
    --history_count;
    prior = history[(history_first + history_count) & (HISTORY - 1)];
    open_article(prior.index, &prior.position);
}

static void follow(const Line *line)
{
    if (line->target == PW_NO_LINK)
        status = "Article not in this collection.";
    else
        open_article(line->target, NULL);
}

static void show_object(UInt16 id, Boolean show)
{
    UInt16 index = FrmGetObjectIndex(form, id);
    if (show)
        FrmShowObject(form, index);
    else
        FrmHideObject(form, index);
}

static void enable(UInt16 id, Boolean enabled)
{
    ControlPtr control = FrmGetObjectPtr(form, FrmGetObjectIndex(form, id));
    if (CtlEnabled(control) != enabled)
        CtlSetEnabled(control, enabled);
}

static void draw_selection(Coord y, Coord row_height)
{
    RectangleType box;
    WinSetTextColor(UIColorGetTableEntryIndex(UIObjectSelectedForeground));
    WinSetForeColor(UIColorGetTableEntryIndex(UIObjectSelectedFill));
    WinSetBackColor(UIColorGetTableEntryIndex(UIObjectSelectedFill));
    RctSetRectangle(&box, MARGIN, y, width - 2 * MARGIN, row_height);
    WinPaintRectangle(&box, 0);
}

/* Top of the status overlay, moved up to cover any row it would cut. */
static Coord status_top(void)
{
    Coord y = body_bottom() - index_height + 1;
    UInt16 i;

    if (reading) {
        for (i = 0; i < line_count; ++i) {
            if (lines[i].y < y && lines[i].y + lines[i].height > y)
                return lines[i].y;
        }
    } else {
        i = (y - BODY_TOP) / index_height;
        if (i < result_count)
            y = BODY_TOP + i * index_height;
    }
    return y;
}

static void draw_content(void)
{
    RectangleType box;
    Char title[PW_TITLE_MAX + 1];
    Coord y;
    UInt16 i;
    Boolean more = false;

    WinPushDrawState();
    FntSetFont(stdFont);
    // Start below the frames of buttons on the heading row.
    RctSetRectangle(&box, 0, BODY_TOP - 1, width, body_bottom() - BODY_TOP + 1);
    WinEraseRectangle(&box, 0);
    if (reading) {
        FntSetFont(boldFont);
        copy_title(title, article.title);
        WinDrawTruncChars(title, StrLen(title), MARGIN, 1, heading_right() - 2 * MARGIN);
        WinDrawLine(MARGIN, 13, heading_right() - MARGIN - 1, 13);
        for (i = 0; i < line_count; ++i) {
            const Line *line = &lines[i];
            FntSetFont(line->kind == PW_HEADING ? boldFont : stdFont);
            if (i == selected_link) {
                WinPushDrawState();
                draw_selection(line->y, line->height);
            }
            if (line->kind == PW_LINK) {
                if (line->first)
                    WinDrawChars(">", 1, MARGIN, line->y);
                WinSetUnderlineMode(solidUnderline);
            } else if (line->kind == PW_LIST && line->first) {
                WinDrawChars("-", 1, MARGIN, line->y);
            }
            WinDrawChars(line->text, line->length, MARGIN + inset(line->kind), line->y);
            WinSetUnderlineMode(noUnderline);
            if (i == selected_link)
                WinPopDrawState();
        }
        enable(PrevButton, before(article_start(), location.position));
        enable(NextButton, next_page.offset < article.end);
    } else {
        if (!collection_open()) {
            FntSetFont(boldFont);
            WinDrawChars("pWiki", 5, MARGIN, 1);
            FntSetFont(stdFont);
        }
        for (i = 0; i < result_count; ++i) {
            y = BODY_TOP + i * index_height;
            if (i == selection) {
                WinPushDrawState();
                draw_selection(y, index_height);
            }
            WinDrawTruncChars(results[i], StrLen(results[i]), MARGIN + 2, y, width - 2 * MARGIN - 4);
            if (i == selection)
                WinPopDrawState();
        }
        if (collection_open() && result_count == index_limit) {
            PwArticle next;
            more = first_result + result_count < archive.search_count &&
                   pw_article(&archive, first_result + result_count, &next) &&
                   pw_matches(&next, query);
        }
        enable(PrevButton, collection_open() && first_result > first_match);
        enable(NextButton, more);
    }
    FntSetFont(stdFont);
    if (status) {
        y = status_top();
        RctSetRectangle(&box, 0, y, width, body_bottom() - y);
        WinEraseRectangle(&box, 0);
        WinDrawTruncChars(status, StrLen(status), MARGIN, body_bottom() - index_height + 1,
                          width - 2 * MARGIN);
    }
    WinPopDrawState();
}

static void draw_form(void)
{
    Boolean searchable = !reading && collection_open();

    FrmSetFocus(form, noFocus);
    show_object(FindLabel, searchable);
    show_object(FindField, searchable);
    show_object(OpenButton, !reading);
    show_object(PacksButton, searchable && archive.search_count < archive.count);
    show_object(BackButton, reading);
    show_object(FindButton, reading);
    FrmEraseForm(form);
    FrmDrawForm(form);
    if (searchable)
        FrmSetFocus(form, FrmGetObjectIndex(form, FindField));
    draw_content();
}

static void resize(void)
{
    static const UInt16 buttons[] = {
        OpenButton, PacksButton, PrevButton, NextButton, BackButton, FindButton
    };
    RectangleType box;
    Coord old_width = width, old_height = height, x;
    UInt16 i, object;
    FontID prior;

    WinGetDisplayExtent(&width, &height);
    RctSetRectangle(&box, 0, 0, width, height);
    WinSetWindowBounds(FrmGetWindowHandle(form), &box);
    FldGetBounds(find, &box);
    // The field ends before the Graffiti shift indicator.
    box.extent.x = heading_right() - 44;
    FldSetBounds(find, &box);
    for (i = 0; i < FrmGetNumberOfObjects(form); ++i) {
        if (FrmGetObjectType(form, i) == frmGraffitiStateObj)
            FrmSetObjectPosition(form, i, heading_right() - 12, 2);
    }
    for (i = 0; i < sizeof(buttons) / sizeof(buttons[0]); ++i) {
        object = FrmGetObjectIndex(form, buttons[i]);
        if (buttons[i] == PrevButton)
            x = width - 78;
        else if (buttons[i] == NextButton)
            x = width - 39;
        else if (buttons[i] == OpenButton || buttons[i] == BackButton)
            x = wide() ? width - 156 : 3;
        else
            x = wide() ? width - 118 : 39;
        FrmSetObjectPosition(form, object, x, wide() ? 1 : height - BUTTON_OFFSET);
    }
    prior = FntSetFont(stdFont);
    index_height = FntLineHeight() + 1;
    FntSetFont(prior);
    index_limit = (body_bottom() - BODY_TOP) / index_height;
    if (!index_limit)
        index_limit = 1;
    if (index_limit > PAGE_LINES)
        index_limit = PAGE_LINES;
    if (old_width != width || old_height != height) {
        page_first = page_count = 0;
        if (reading)
            load_page();
        else if (collection_open())
            load_results();
    }
}

static void scroll_results(Boolean forward, Boolean by_page)
{
    UInt32 next_index, start;
    PwArticle match;

    if (!result_count)
        return;
    next_index = first_result + selection;
    if (forward)
        next_index = by_page ? first_result + result_count : next_index + 1;
    else if (by_page)
        next_index = first_result - first_match > index_limit ? first_result - index_limit : first_match;
    else if (next_index > first_match)
        --next_index;
    if (next_index >= archive.search_count || !pw_article(&archive, next_index, &match) ||
        !pw_matches(&match, query))
        return;

    start = first_result;
    if (by_page || next_index < start)
        start = next_index;
    else if (next_index >= start + result_count)
        start = next_index - result_count + 1;
    selection = (UInt16)(next_index - start);
    if (start != first_result) {
        first_result = start;
        load_results();
    }
}

static Boolean action(UInt16 control)
{
    switch (control) {
    case OpenButton:
        open_card();
        draw_form();
        return true;
    case PacksButton:
        open_article(archive.search_count, NULL);
        draw_form();
        return true;
    case BackButton:
        back();
        draw_form();
        return true;
    case FindButton:
        return_to_index();
        draw_form();
        return true;
    case PrevButton:
    case NextButton:
        if (reading)
            change_page(control == NextButton);
        else if (collection_open())
            scroll_results(control == NextButton, true);
        draw_content();
        return true;
    default:
        return false;
    }
}

/* Messages about a missing collection stay until one opens. */
static Boolean dismiss(void)
{
    if (!status || !collection_open())
        return false;
    status = NULL;
    draw_content();
    return true;
}

static Boolean tap(Coord y)
{
    UInt16 i;

    // A tap on the message only dismisses it.
    if (dismiss() && y >= status_top() && y < body_bottom())
        return true;
    if (y < BODY_TOP || y >= body_bottom() || !collection_open())
        return false;
    if (!reading) {
        i = (y - BODY_TOP) / index_height;
        if (i < result_count) {
            selection = i;
            open_article(first_result + i, NULL);
            draw_form();
            return true;
        }
        return false;
    }
    for (i = 0; i < line_count; ++i) {
        if (lines[i].kind == PW_LINK && y >= lines[i].y && y < lines[i].y + lines[i].height) {
            follow(&lines[i]);
            draw_form();
            return true;
        }
    }
    return false;
}

static void select_link(Boolean forward)
{
    Int16 row = selected_link < 0 && !forward ? 0 : selected_link;
    UInt16 steps;

    for (steps = 0; steps < line_count; ++steps) {
        row = (row + (forward ? 1 : -1) + line_count) % line_count;
        if (lines[row].kind == PW_LINK &&
            (row == 0 || lines[row].first || lines[row - 1].kind != PW_LINK)) {
            selected_link = row;
            draw_content();
            return;
        }
    }
}

static WChar dana_key(WChar chr, UInt16 code)
{
    switch (chr) {
    case chrUpArrow: return vchrRockerUp;
    case chrDownArrow: return vchrRockerDown;
    case chrLineFeed: return chrCarriageReturn;
    case chrLeftArrow: return reading ? vchrRockerLeft : chr;
    case chrRightArrow: return reading ? vchrRockerRight : chr;
    case danaVirtualKey: break;
    default: return chr;
    }

    switch (code & 0xff) {
    case danaKeyUp:
        return (code & danaFnModifier) ? vchrPageUp : vchrRockerUp;
    case danaKeyDown:
        return (code & danaFnModifier) ? vchrPageDown : vchrRockerDown;
    case danaKeyLeft:
        return reading ? vchrRockerLeft : danaVirtualKey;
    case danaKeyRight:
        return reading ? vchrRockerRight : danaVirtualKey;
    case danaKeyEnter:
        return chrCarriageReturn;
    case danaKeyEscape:
        return chrEscape;
    case danaKeyTab:
        return (code & danaShiftModifiers) ? vchrPrevField : chrHorizontalTabulation;
    default:
        return danaVirtualKey;
    }
}

static Boolean dana_shortcut(const EventType *event)
{
    WChar chr = event->data.keyDown.chr;
    UInt16 code = event->data.keyDown.keyCode;

    if (chr == danaVirtualKey && (code & danaCtrlModifier)) {
        switch (code & 0xff) {
        case danaKeyF: chr = 'f'; break;
        case danaKeyO: chr = 'o'; break;
        case danaKeyP: chr = 'p'; break;
        }
    } else if (!(event->data.keyDown.modifiers & (controlKeyMask | commandKeyMask))) {
        return false;
    }
    dismiss();
    switch (chr) {
    case 'o': case 'O': case 0x0f:
        return action(OpenButton);
    case 'p': case 'P': case 0x10:
        return collection_open() && archive.search_count < archive.count && action(PacksButton);
    case 'f': case 'F': case 0x06:
        return reading && action(FindButton);
    default:
        return false;
    }
}

static Boolean key(EventPtr event)
{
    WChar chr = event->data.keyDown.chr;
    UInt16 code, i;

    if (dana_keyboard)
        chr = dana_key(chr, event->data.keyDown.keyCode);
    // The navigator reports directions on press and Select on release.
    if (chr == 0x0503) {
        code = event->data.keyDown.keyCode & 0x1f1f;
        if (code == 0x1000)
            chr = vchrRockerCenter;
        else {
            if (!(event->data.keyDown.modifiers & autoRepeatKeyMask))
                code &= code >> 8;
            switch (code & 0x1f) {
            case 1: chr = vchrRockerUp; break;
            case 2: chr = vchrRockerDown; break;
            case 4: chr = vchrRockerLeft; break;
            case 8: chr = vchrRockerRight; break;
            default: return true;
            }
        }
    }

    // Navigator releases ignored above leave the message up.
    dismiss();
    switch (chr) {
    case vchrRockerUp:
    case vchrRockerDown:
        if (reading)
            return action(chr == vchrRockerUp ? PrevButton : NextButton);
        if (collection_open()) {
            scroll_results(chr == vchrRockerDown, false);
            draw_content();
        }
        return true;
    case vchrPageUp:
    case vchrPageDown:
        return action(chr == vchrPageUp ? PrevButton : NextButton);
    case chrEscape:
    case vchrRockerLeft:
        return reading && action(BackButton);
    case chrHorizontalTabulation:
    case vchrNextField:
    case vchrPrevField:
        if (!reading)
            return false;
        select_link(chr != vchrPrevField && !(event->data.keyDown.modifiers & shiftKeyMask));
        return true;
    case chrCarriageReturn:
    case vchrRockerCenter:
    case vchrRockerRight:
        if (reading) {
            if (selected_link >= 0) {
                follow(&lines[selected_link]);
                draw_form();
                return true;
            }
            for (i = 0; i < line_count; ++i) {
                if (lines[i].kind == PW_LINK) {
                    follow(&lines[i]);
                    draw_form();
                    break;
                }
            }
        } else if (result_count) {
            open_article(first_result + selection, NULL);
            draw_form();
        }
        return true;
    default:
        return false;
    }
}

static Boolean handle_form(EventPtr event)
{
    switch (event->eType) {
    case frmOpenEvent:
        if (dia) {
            FrmSetDIAPolicyAttr(form, frmDIAPolicyCustom);
            WinSetConstraintsSize(FrmGetWindowHandle(form), 160, 225, 225, 160, 160, 225);
            PINSetInputTriggerState(pinInputTriggerEnabled);
            PINSetInputAreaState(pinInputAreaUser);
        }
        resize();
        open_card();
        draw_form();
        return true;
    case frmUpdateEvent:
        draw_form();
        return true;
    case ctlSelectEvent:
        return action(event->data.ctlSelect.controlID);
    case penDownEvent:
        return tap(event->screenY);
    case keyDownEvent:
        return key(event);
    default:
        return false;
    }
}

UInt32 PilotMain(UInt16 command, MemPtr params, UInt16 flags)
{
    EventType event;
    UInt32 version;
    VolumeInfoType volume;

    (void)params;
    (void)flags;
    if (command != sysAppLaunchCmdNormalLaunch)
        return errNone;
    if (FtrGet(sysFtrCreator, sysFtrNumROMVersion, &version) != errNone ||
        version < sysMakeROMVersion(3, 5, 0, sysROMStageDevelopment, 0)) {
        FrmAlert(NeedPalmOS35);
        return sysErrRomIncompatible;
    }
    dia = version >= sysMakeROMVersion(5, 0, 0, sysROMStageDevelopment, 0) &&
          FtrGet(pinCreator, pinFtrAPIVersion, &version) == errNone && version >= pinAPIVersion1_1;
    dana_keyboard = FtrGet('WTAP', danaKeyboardFeature, &version) == errNone;
    vfs = FtrGet(sysFileCVFSMgr, vfsFtrIDVersion, &version) == errNone;
    FrmGotoForm(MainForm);
    do {
        EvtGetEvent(&event, evtWaitForever);
        if (SysHandleEvent(&event))
            continue;
        if (event.eType == frmLoadEvent) {
            form = FrmInitForm(event.data.frmLoad.formID);
            FrmSetActiveForm(form);
            FrmSetEventHandler(form, handle_form);
            find = FrmGetObjectPtr(form, FrmGetObjectIndex(form, FindField));
        } else if ((UInt16)event.eType == winDisplayChangedEvent && form) {
            // Reopened by hand, so it is left as the user has it from here.
            if (input_closed && PINGetInputAreaState() == pinInputAreaOpen)
                input_closed = false;
            resize();
            draw_form();
        } else {
            if (card.file && (event.eType == penDownEvent || event.eType == keyDownEvent ||
                              event.eType == winEnterEvent) &&
                VFSVolumeInfo(card.volume, &volume) == vfsErrVolumeBadRef) {
                close_collection();
                restore_input();
                reading = false;
                result_count = history_count = 0;
                status = "Insert a card and tap Open.";
                draw_form();
                continue;
            }
            if (form && dana_keyboard && event.eType == keyDownEvent && dana_shortcut(&event))
                continue;
            FrmDispatchEvent(&event);
            if (form && event.eType != appStopEvent && update_query())
                draw_content();
        }
    } while (event.eType != appStopEvent);
    FrmCloseAllForms();
    close_collection();
    return errNone;
}
