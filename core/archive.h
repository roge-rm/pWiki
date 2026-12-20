#ifndef PWIKI_ARCHIVE_H
#define PWIKI_ARCHIVE_H

#define PW_TITLE_MAX 120
#define PW_TEXT_MAX 120
#define PW_HEADING 1
#define PW_PARAGRAPH 2
#define PW_LIST 3
#define PW_LINK 4
#define PW_CONTINUATION 5
#define PW_NO_LINK 0xffffffffUL

typedef unsigned short PwChar;
typedef int (*PwRead)(void *context, unsigned long offset, unsigned char *data,
                      unsigned int size);

typedef struct {
    PwRead read;
    void *context;
    unsigned long size;
    unsigned long count;
    unsigned long search_count;
    unsigned long index_start;
    unsigned long data_start;
} PwArchive;

typedef struct {
    PwChar title[PW_TITLE_MAX + 1];
    unsigned long start;
    unsigned long end;
} PwArticle;

typedef struct {
    PwChar text[PW_TEXT_MAX + 1];
    unsigned long target;
    unsigned long next;
    unsigned int kind;
} PwRecord;

int pw_open(PwArchive *archive, PwRead read, void *context, unsigned long size);
int pw_article(const PwArchive *archive, unsigned long index, PwArticle *article);
int pw_prefix(const PwArchive *archive, const PwChar *query, unsigned long *index);
int pw_matches(const PwArticle *article, const PwChar *query);
int pw_record(const PwArchive *archive, const PwArticle *article,
              unsigned long offset, PwRecord *record);
int pw_previous(const PwArchive *archive, const PwArticle *article,
                unsigned long offset, unsigned long *previous);

#endif
