/* Host mock of the Fenestra "card.files" service for the .SEL persistence tests (modules/common/zf_sel.h users).
 * Create-only semantics like the real service: FX_FILE_CREATE_EXCLUSIVE fails on an existing name; no overwrite/delete.
 * Include after the module (needs fenestra_sdk.h types).  card_handle() returns 1 when it answered the request. */
#ifndef ZF_SEL_CARD_MOCK_H
#define ZF_SEL_CARD_MOCK_H
#include <assert.h>
#include <string.h>

#define CARD_FILES_HANDLE  UINT64_C(0x7700)
#define CARD_FILE_HANDLE0  UINT64_C(0x8000)
#define CARD_MAX_FILES     640u

typedef struct { int used; char name[16]; char text[64]; uint32_t len; } CardFile;
static CardFile card_files[CARD_MAX_FILES];
static int      card_open_handles[CARD_MAX_FILES];
static int      card_present = 1;        /* 0: opening card.files fails (no card / no service) */
static int      card_fail_create;        /* every exclusive create fails */
static int      card_fail_write;         /* every write fails */
static uint32_t card_probe_opens;        /* read-only opens (probe + read) */
static uint32_t card_creates;            /* successful creates */

static inline void card_reset(void) {
    memset(card_files, 0, sizeof(card_files));
    memset(card_open_handles, 0, sizeof(card_open_handles));
    card_present = 1; card_fail_create = 0; card_fail_write = 0;
    card_probe_opens = 0u; card_creates = 0u;
}
static inline int card_find(const char *name) {
    for (uint32_t i = 0u; i < CARD_MAX_FILES; ++i) if (card_files[i].used && strcmp(card_files[i].name, name) == 0) return (int)i;
    return -1;
}
static inline int card_put(const char *name, const char *text) {
    for (uint32_t i = 0u; i < CARD_MAX_FILES; ++i) {
        if (card_files[i].used) continue;
        card_files[i].used = 1;
        strncpy(card_files[i].name, name, sizeof(card_files[i].name) - 1u);
        strncpy(card_files[i].text, text, sizeof(card_files[i].text) - 1u);
        card_files[i].len = (uint32_t)strlen(card_files[i].text);
        return (int)i;
    }
    assert(0 && "card full");
    return -1;
}
static inline uint32_t card_count(void) {
    uint32_t n = 0u;
    for (uint32_t i = 0u; i < CARD_MAX_FILES; ++i) n += card_files[i].used ? 1u : 0u;
    return n;
}
static inline uint32_t card_open_count(void) {
    uint32_t n = 0u;
    for (uint32_t i = 0u; i < CARD_MAX_FILES; ++i) n += card_open_handles[i] ? 1u : 0u;
    return n;
}
static inline const char *card_text(const char *name) { int i = card_find(name); return i < 0 ? 0 : card_files[i].text; }

static inline int card_handle(const FxServiceRequest *q, FxServiceReply *r) {
    if (q->operation != FX_S_PLATFORM) return 0;
    uint32_t op = (uint32_t)q->arg[0];
    if (op == FX_BIND_OPEN) {
        if (strcmp((const char *)q->data, "card.files") != 0) return 0;
        if (card_present) r->value[0] = CARD_FILES_HANDLE; else r->result = FX_CAPABILITY;
        return 1;
    }
    if (op != FX_BIND_CALL || q->arg[1] != CARD_FILES_HANDLE) return 0;
    assert(card_present);
    FxFileRequest fr;
    assert(q->bytes >= sizeof(fr));
    memcpy(&fr, q->data, sizeof(fr));
    uint32_t sub = (uint32_t)q->arg[2];
    if (sub == FX_FILE_OPEN) {
        assert(q->bytes == sizeof(fr));
        assert(strlen(fr.name) == 12u && strcmp(fr.name + 8, ".sel") == 0);   /* 8.3 name, lower case */
        for (uint32_t i = 0u; i < 12u; ++i) assert(!(fr.name[i] >= 'A' && fr.name[i] <= 'Z'));
        int idx = card_find(fr.name);
        if (fr.mode == FX_FILE_READ_ONLY) {
            ++card_probe_opens;
            if (idx < 0) { r->result = FX_IO; return 1; }
        } else {
            assert(fr.mode == FX_FILE_CREATE_EXCLUSIVE);
            if (idx >= 0 || card_fail_create) { r->result = FX_STATE; return 1; }
            idx = card_put(fr.name, "");
            ++card_creates;
        }
        assert(!card_open_handles[idx]);
        card_open_handles[idx] = 1;
        r->value[0] = CARD_FILE_HANDLE0 + (uint64_t)idx;
        return 1;
    }
    assert(fr.handle >= CARD_FILE_HANDLE0 && fr.handle < CARD_FILE_HANDLE0 + CARD_MAX_FILES);
    uint32_t idx = (uint32_t)(fr.handle - CARD_FILE_HANDLE0);
    assert(card_open_handles[idx]);
    CardFile *f = &card_files[idx];
    if (sub == FX_FILE_READ) {
        uint32_t n = f->len < fr.bytes ? f->len : fr.bytes;
        memcpy(r->data, f->text, n);
        r->bytes = n;
    } else if (sub == FX_FILE_WRITE) {
        assert(q->bytes == sizeof(fr) + fr.bytes && fr.bytes < 32u);
        if (card_fail_write) { r->result = FX_IO; return 1; }
        assert(f->len + fr.bytes < sizeof(f->text));
        memcpy(f->text + f->len, q->data + sizeof(fr), fr.bytes);
        f->len += fr.bytes;
        f->text[f->len] = '\0';
    } else if (sub == FX_FILE_CLOSE) {
        card_open_handles[idx] = 0;
    } else {
        r->result = FX_ARGUMENT;
    }
    return 1;
}
#endif
