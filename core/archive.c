#include "archive.h"

#define HEADER_SIZE 16
#define INDEX_SIZE 256
#define RECORD_HEADER 8
#define RECORD_TRAILER 2

static unsigned int read16(const unsigned char *bytes)
{
    return bytes[0] | ((unsigned int)bytes[1] << 8);
}

static unsigned long read32(const unsigned char *bytes)
{
    return read16(bytes) | ((unsigned long)read16(bytes + 2) << 16);
}

static int decode(const unsigned char *bytes, PwChar *text, unsigned int length)
{
    unsigned int i;

    for (i = 0; i < length; ++i) {
        text[i] = read16(bytes + i * 2);
        if (text[i] < 32 || (text[i] >= 0xd800 && text[i] <= 0xdfff))
            return 0;
    }
    text[length] = 0;
    return 1;
}

int pw_open(PwArchive *archive, PwRead read, void *context, unsigned long size)
{
    unsigned char bytes[HEADER_SIZE];
    unsigned long version, count, search_count, index_start, data_start;

    if (size < HEADER_SIZE || !read(context, 0, bytes, HEADER_SIZE) ||
        bytes[0] != 'P' || bytes[1] != 'W' || bytes[2] != 'I' ||
        bytes[3] != 'K')
        return 0;
    version = read32(bytes + 4);
    count = read32(bytes + 8);
    data_start = read32(bytes + 12);
    search_count = count;
    index_start = HEADER_SIZE;
    if (version == 2) {
        index_start += 4;
        if (size < index_start || !read(context, HEADER_SIZE, bytes, 4))
            return 0;
        search_count = read32(bytes);
        if (search_count >= count)
            return 0;
    } else if (version != 1) {
        return 0;
    }
    if (!search_count || count > (size - index_start) / INDEX_SIZE ||
        data_start != index_start + count * INDEX_SIZE || data_start >= size)
        return 0;
    archive->read = read;
    archive->context = context;
    archive->size = size;
    archive->count = count;
    archive->search_count = search_count;
    archive->index_start = index_start;
    archive->data_start = data_start;
    return 1;
}

int pw_article(const PwArchive *archive, unsigned long index, PwArticle *article)
{
    unsigned char bytes[INDEX_SIZE], following[4];
    unsigned int length;

    if (index >= archive->count ||
        !archive->read(archive->context, archive->index_start + index * INDEX_SIZE,
                       bytes, INDEX_SIZE))
        return 0;
    article->start = read32(bytes);
    length = read16(bytes + 4);
    if (!length || length > PW_TITLE_MAX || read16(bytes + 6) ||
        !decode(bytes + 8, article->title, length))
        return 0;
    article->end = archive->size;
    if (index + 1 < archive->count) {
        if (!archive->read(archive->context, archive->index_start + (index + 1) * INDEX_SIZE,
                           following, sizeof(following)))
            return 0;
        article->end = read32(following);
    }
    return article->start >= archive->data_start && article->end <= archive->size &&
           article->end > article->start &&
           (index || article->start == archive->data_start);
}

static PwChar fold(PwChar character)
{
    if (character >= 'A' && character <= 'Z')
        return (PwChar)(character + ('a' - 'A'));
    return character;
}

static int compare(const PwChar *title, const PwChar *query)
{
    while (*query && fold(*title) == fold(*query)) {
        ++title;
        ++query;
    }
    if (!*query)
        return 0;
    return fold(*title) < fold(*query) ? -1 : 1;
}

int pw_prefix(const PwArchive *archive, const PwChar *query, unsigned long *index)
{
    unsigned long first, last, middle;
    PwArticle article;

    first = 0;
    last = archive->search_count;
    while (first < last) {
        middle = first + (last - first) / 2;
        if (!pw_article(archive, middle, &article))
            return 0;
        if (compare(article.title, query) < 0)
            first = middle + 1;
        else
            last = middle;
    }
    *index = first;
    return 1;
}

int pw_matches(const PwArticle *article, const PwChar *query)
{
    return compare(article->title, query) == 0;
}

int pw_record(const PwArchive *archive, const PwArticle *article,
              unsigned long offset, PwRecord *record)
{
    unsigned char bytes[RECORD_HEADER + PW_TEXT_MAX * 2 + RECORD_TRAILER];
    unsigned int length, payload;

    if (offset < article->start || offset >= article->end ||
        article->end - offset < RECORD_HEADER + RECORD_TRAILER ||
        !archive->read(archive->context, offset, bytes, RECORD_HEADER))
        return 0;
    record->kind = bytes[0];
    length = read16(bytes + 2);
    record->target = read32(bytes + 4);
    if (bytes[1] || record->kind < PW_HEADING || record->kind > PW_CONTINUATION ||
        !length || length > PW_TEXT_MAX ||
        (record->target != PW_NO_LINK &&
         (record->kind != PW_LINK || record->target >= archive->count)))
        return 0;
    payload = length * 2 + RECORD_TRAILER;
    if (article->end - offset - RECORD_HEADER < payload ||
        !archive->read(archive->context, offset + RECORD_HEADER,
                       bytes + RECORD_HEADER, payload) ||
        read16(bytes + RECORD_HEADER + length * 2) != RECORD_HEADER + payload ||
        !decode(bytes + RECORD_HEADER, record->text, length))
        return 0;
    record->next = offset + RECORD_HEADER + payload;
    return 1;
}

int pw_previous(const PwArchive *archive, const PwArticle *article,
                unsigned long offset, unsigned long *previous)
{
    unsigned char bytes[RECORD_TRAILER];
    unsigned int length;

    if (offset <= article->start || offset > article->end ||
        offset - article->start < RECORD_TRAILER ||
        !archive->read(archive->context, offset - RECORD_TRAILER, bytes, sizeof(bytes)))
        return 0;
    length = read16(bytes);
    if (length < RECORD_HEADER + 2 + RECORD_TRAILER || length > offset - article->start)
        return 0;
    *previous = offset - length;
    return 1;
}
