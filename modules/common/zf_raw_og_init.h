/* zf_raw_og_init.h - Idempotent, Resumable Shared RAW + 3:2 Open Gate Installer (Slice 0B).
 *
 * Included by BOTH `zf-prores-raw.wlm` (claim_slot = 0) and `zf-nraw.wlm` (claim_slot = 1)
 * AFTER `zf_vidhub_ensure` has completed (`hub_pa != 0`).
 *
 * Uses a 2-party Burns-Lamport lock on `hub->hdr.raw_og_claim[0..1]` so whichever RAW module
 * loads first installs Slice 0B (`0x41290000..0x41293FFF`) and all shared sensor/ISP/BE/JT/OMIT/
 * R_Fix2/Slice-D/Slice-B2/TENC/NCTG/NRMT/MTP/Sanitizer hooks ONCE, and the second module sees
 * `raw_og_magic == ZF_RAW_OG_MAGIC` and completes in 1 read!
 */
#ifndef ZF_RAW_OG_INIT_H
#define ZF_RAW_OG_INIT_H

#include "zf_suite_abi.h"
#include "zf_raw_og_payload.h"

#define ZF_ROG_MAX_WAIT_SPINS  65536u

enum {
    ZF_ROG_IDLE = 0u,
    ZF_ROG_CHECK_MAGIC,
    ZF_ROG_WAIT_CLAIMS_ZERO,
    ZF_ROG_CLAIM_SET,
    ZF_ROG_CLAIM_CLEAN,
    ZF_ROG_CLAIM_PEER,
    ZF_ROG_CLAIM_DROP,
    ZF_ROG_CLAIM_DROP_CLN,
    ZF_ROG_LOCKED_MAGIC,
    ZF_ROG_XL_R,
    ZF_ROG_XL_W,
    ZF_ROG_CAVE_WR,
    ZF_ROG_CAVE_CLN,
    ZF_ROG_CAVE_ISYNC,
    ZF_ROG_DECL_INIT,
    ZF_ROG_OPEN_INIT,
    ZF_ROG_CALL_INIT,
    ZF_ROG_DATA64,
    ZF_ROG_DATA32_RD,
    ZF_ROG_DATA32_WR,
    ZF_ROG_DATA32_CLN,
    ZF_ROG_TEXT,
    ZF_ROG_PUB_MAGIC,
    ZF_ROG_PUB_REL_CLAIM,
    ZF_ROG_PUB_CLN,
    ZF_ROG_ABORT_REL_CLAIM,
    ZF_ROG_ABORT_CLN
};

typedef struct {
    uint32_t op;
    uint32_t ok;
    uint32_t claim_slot;        /* 0 for zf-prores-raw, 1 for zf-nraw */
    uint32_t idx;
    uint32_t wait_spins;
    uint32_t holding_claim;
    uint64_t hub_pa;
    uint64_t page_pa[ZF_RAW_OG_PAGES];
    uint64_t init_fn_h;
    ZfPatchDataU64 p64;
    ZfPatchU32Dram p32;
} ZfRawOgInit;

static inline int zf_rog_fail(ZfRawOgInit *st) {
    if (st->holding_claim != 0u) {
        st->op = ZF_ROG_ABORT_REL_CLAIM;
        return 1;
    }
    st->op = ZF_ROG_IDLE;
    return 0;
}

static inline void zf_raw_og_fn_name(uint32_t slot, char *out) {
    const char pre[] = "zf.rog.init.";
    uint32_t p = 0u;
    for (; pre[p]; ++p) out[p] = pre[p];
    out[p++] = (char)('0' + (slot & 3u));
    out[p] = '\0';
}

static inline void zf_vidhub_ensure_raw_og_begin(ZfRawOgInit *st, uint64_t hub_pa, uint32_t claim_slot) {
    uint8_t *z = (uint8_t *)st;
    for (uint32_t i = 0u; i < (uint32_t)sizeof(*st); ++i) z[i] = 0u;
    st->hub_pa = hub_pa;
    st->claim_slot = claim_slot & 1u;
    st->op = (hub_pa >= ZF_DRAM_MIN) ? ZF_ROG_CHECK_MAGIC : ZF_ROG_IDLE;
}

static inline FxResult zf_vidhub_ensure_raw_og_submit(ZfRawOgInit *st, FxSdkClient *c, const FxServiceModule *api,
                                                      uint64_t trans_h, uint64_t mach_h) {
    const uint64_t claim_pa = st->hub_pa + ZF_VH_OFF_RAW_OG_CLAIM + st->claim_slot;
    const uint64_t peer_pa  = st->hub_pa + ZF_VH_OFF_RAW_OG_CLAIM + (st->claim_slot ^ 1u);
    switch (st->op) {
    case ZF_ROG_CHECK_MAGIC:
    case ZF_ROG_LOCKED_MAGIC:
        return zf_submit_mach_read(c, api, mach_h, st->hub_pa + ZF_VH_OFF_RAW_OG_MAGIC, 4u);
    case ZF_ROG_WAIT_CLAIMS_ZERO:
        return zf_submit_mach_read(c, api, mach_h, st->hub_pa + ZF_VH_OFF_RAW_OG_CLAIM, 4u);
    case ZF_ROG_CLAIM_SET:
        return zf_submit_mach_write(c, api, mach_h, claim_pa, 1u, 1u);
    case ZF_ROG_CLAIM_CLEAN:
    case ZF_ROG_CLAIM_DROP_CLN:
    case ZF_ROG_ABORT_CLN:
        return zf_submit_mach_clean(c, api, mach_h, st->hub_pa + ZF_VH_OFF_RAW_OG_CLAIM, 4u);
    case ZF_ROG_CLAIM_PEER:
        return zf_submit_mach_read(c, api, mach_h, peer_pa, 1u);
    case ZF_ROG_CLAIM_DROP:
    case ZF_ROG_PUB_REL_CLAIM:
    case ZF_ROG_ABORT_REL_CLAIM:
        return zf_submit_mach_write(c, api, mach_h, claim_pa, 0u, 1u);
    case ZF_ROG_XL_R:
        return zf_submit_xl_read(c, api, trans_h, ZF_RAW_OG_VA + (uint64_t)st->idx * 0x1000u);
    case ZF_ROG_XL_W:
        return zf_submit_xl_write(c, api, trans_h, st->page_pa[st->idx]);
    case ZF_ROG_CAVE_WR: {
        const uint32_t nwords = (uint32_t)(sizeof(zf_raw_og_words) / sizeof(zf_raw_og_words[0]));
        const uint32_t byte_off = st->idx * 4u;
        const uint64_t dst_pa = st->page_pa[byte_off >> 12] + (byte_off & 0xfffu);
        if (st->idx + 1u < nwords && ((byte_off & 0xfffu) <= 0xff8u) && ((dst_pa & 7u) == 0u)) {
            const uint64_t q = (uint64_t)zf_raw_og_words[st->idx] | ((uint64_t)zf_raw_og_words[st->idx + 1u] << 32);
            return zf_submit_mach_write(c, api, mach_h, dst_pa, q, 8u);
        }
        return zf_submit_mach_write(c, api, mach_h, dst_pa, zf_raw_og_words[st->idx], 4u);
    }
    case ZF_ROG_CAVE_CLN:
        return zf_submit_mach_clean(c, api, mach_h, st->page_pa[0], ZF_RAW_OG_BYTES);
    case ZF_ROG_CAVE_ISYNC:
        return zf_submit_mach_isync(c, api, mach_h, ZF_RAW_OG_VA, ZF_RAW_OG_BYTES);
    case ZF_ROG_DECL_INIT: {
        FxBindingInfo b;
        uint8_t *z = (uint8_t *)&b;
        for (uint32_t i = 0u; i < (uint32_t)sizeof(b); ++i) z[i] = 0u;
        b.kind = FX_BIND_FUNCTION;
        b.abi = FX_CALL_U64_8;
        b.version = 1u;
        b.capabilities = FX_SDK_NATIVE;
        b.address = ZF_RAW_OG_FN_EL1_INIT_VA;
        zf_raw_og_fn_name(st->claim_slot, b.name);
        return fx_sdk_declare(c, api, &b);
    }
    case ZF_ROG_OPEN_INIT: {
        char nm[16];
        zf_raw_og_fn_name(st->claim_slot, nm);
        return fx_sdk_open(c, api, nm, 1u);
    }
    case ZF_ROG_CALL_INIT: {
        const uint64_t a[8] = { st->page_pa[0], st->hub_pa, 0u, 0u, 0u, 0u, 0u, 0u };
        return fx_sdk_platform(c, api, FX_BIND_CALL, st->init_fn_h, 0u, 0u, a, (uint32_t)sizeof(a));
    }
    case ZF_ROG_DATA64:
        return zf_patch_data_u64_submit(&st->p64, c, api, mach_h);
    case ZF_ROG_DATA32_RD:
        return zf_submit_mach_read(c, api, mach_h, zf_raw_og_data_u32_patches[st->idx].vma, 4u);
    case ZF_ROG_DATA32_WR:
        return zf_submit_mach_write(c, api, mach_h, zf_raw_og_data_u32_patches[st->idx].vma,
                                    zf_raw_og_data_u32_patches[st->idx].new_v, 4u);
    case ZF_ROG_DATA32_CLN:
        return zf_submit_mach_clean(c, api, mach_h, zf_raw_og_data_u32_patches[st->idx].vma, 4u);
    case ZF_ROG_TEXT:
        return zf_patch_u32_dram_submit(&st->p32, c, api, trans_h, mach_h);
    case ZF_ROG_PUB_MAGIC:
        return zf_submit_mach_write(c, api, mach_h, st->hub_pa + ZF_VH_OFF_RAW_OG_MAGIC, ZF_RAW_OG_MAGIC, 4u);
    case ZF_ROG_PUB_CLN:
        return zf_submit_mach_clean(c, api, mach_h, st->hub_pa, 64u);
    default:
        return FX_STATE;
    }
}

static inline int zf_vidhub_ensure_raw_og_reply(ZfRawOgInit *st, const FxServiceReply *rp) {
    if (!rp) { st->op = ZF_ROG_IDLE; return 0; }
    switch (st->op) {
    case ZF_ROG_CHECK_MAGIC:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        if ((uint32_t)rp->value[0] == ZF_RAW_OG_MAGIC) { st->ok = 1u; st->op = ZF_ROG_IDLE; return 0; }
        st->op = ZF_ROG_WAIT_CLAIMS_ZERO; return 1;
    case ZF_ROG_WAIT_CLAIMS_ZERO:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        if ((rp->value[0] & 0xffffu) != 0u) {
            if (++st->wait_spins > ZF_ROG_MAX_WAIT_SPINS) return zf_rog_fail(st);
            st->op = ZF_ROG_CHECK_MAGIC; return 1;
        }
        st->op = ZF_ROG_CLAIM_SET; return 1;
    case ZF_ROG_CLAIM_SET:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        st->holding_claim = 1u;
        st->op = ZF_ROG_CLAIM_CLEAN; return 1;
    case ZF_ROG_CLAIM_CLEAN:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        st->op = ZF_ROG_CLAIM_PEER; return 1;
    case ZF_ROG_CLAIM_PEER:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        if ((rp->value[0] & 0xffu) != 0u) {
            if (st->claim_slot == 1u) {
                st->op = ZF_ROG_CLAIM_DROP; return 1;
            }
            if (++st->wait_spins > ZF_ROG_MAX_WAIT_SPINS) return zf_rog_fail(st);
            return 1;
        }
        st->op = ZF_ROG_LOCKED_MAGIC; return 1;
    case ZF_ROG_CLAIM_DROP:
        st->holding_claim = 0u;
        st->op = ZF_ROG_CLAIM_DROP_CLN; return 1;
    case ZF_ROG_CLAIM_DROP_CLN:
        if (++st->wait_spins > ZF_ROG_MAX_WAIT_SPINS) return zf_rog_fail(st);
        st->op = ZF_ROG_CHECK_MAGIC; return 1;
    case ZF_ROG_LOCKED_MAGIC:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        if ((uint32_t)rp->value[0] == ZF_RAW_OG_MAGIC) {
            st->op = ZF_ROG_PUB_REL_CLAIM; return 1;
        }
        st->idx = 0u;
        st->op = ZF_ROG_XL_R; return 1;
    case ZF_ROG_XL_R:
        if (!zf_pa_from_reply(rp, ZF_RAW_OG_VA + (uint64_t)st->idx * 0x1000u, &st->page_pa[st->idx])) {
            return zf_rog_fail(st);
        }
        if (st->idx > 0u && st->page_pa[st->idx] != st->page_pa[0] + (uint64_t)st->idx * 0x1000u) {
            return zf_rog_fail(st);
        }
        st->op = ZF_ROG_XL_W; return 1;
    case ZF_ROG_XL_W:
        if (!zf_pa_from_reply(rp, st->page_pa[st->idx], 0)) return zf_rog_fail(st);
        if (++st->idx < ZF_RAW_OG_PAGES) { st->op = ZF_ROG_XL_R; return 1; }
        st->idx = 0u;
        st->op = ZF_ROG_CAVE_WR; return 1;
    case ZF_ROG_CAVE_WR: {
        if (rp->result != FX_OK) return zf_rog_fail(st);
        const uint32_t nwords = (uint32_t)(sizeof(zf_raw_og_words) / sizeof(zf_raw_og_words[0]));
        const uint32_t byte_off = st->idx * 4u;
        const uint64_t dst_pa = st->page_pa[byte_off >> 12] + (byte_off & 0xfffu);
        const uint32_t step = (st->idx + 1u < nwords && ((byte_off & 0xfffu) <= 0xff8u) && ((dst_pa & 7u) == 0u)) ? 2u : 1u;
        st->idx += step;
        if (st->idx < nwords) return 1;
        st->op = ZF_ROG_CAVE_CLN; return 1;
    }
    case ZF_ROG_CAVE_CLN:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        st->op = ZF_ROG_CAVE_ISYNC; return 1;
    case ZF_ROG_CAVE_ISYNC:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        st->op = ZF_ROG_DECL_INIT; return 1;
    case ZF_ROG_DECL_INIT:
        st->op = ZF_ROG_OPEN_INIT; return 1;
    case ZF_ROG_OPEN_INIT:
        if (rp->result != FX_OK || rp->value[0] == 0u) return zf_rog_fail(st);
        st->init_fn_h = rp->value[0];
        st->op = ZF_ROG_CALL_INIT; return 1;
    case ZF_ROG_CALL_INIT:
        if (rp->result != FX_OK || (uint32_t)rp->value[0] != ZF_RAW_OG_MAGIC) return zf_rog_fail(st);
        st->idx = 0u;
        zf_patch_data_u64_begin(&st->p64, zf_raw_og_data_u64_patches[0].vma,
                                zf_raw_og_data_u64_patches[0].orig_v, zf_raw_og_data_u64_patches[0].new_v);
        st->op = ZF_ROG_DATA64; return 1;
    case ZF_ROG_DATA64: {
        if (zf_patch_data_u64_reply(&st->p64, rp)) return 1;
        if (!st->p64.ok) return zf_rog_fail(st);
        const uint32_t n64 = (uint32_t)(sizeof(zf_raw_og_data_u64_patches) / sizeof(zf_raw_og_data_u64_patches[0]));
        if (++st->idx < n64) {
            zf_patch_data_u64_begin(&st->p64, zf_raw_og_data_u64_patches[st->idx].vma,
                                    zf_raw_og_data_u64_patches[st->idx].orig_v, zf_raw_og_data_u64_patches[st->idx].new_v);
            return 1;
        }
        st->idx = 0u;
        st->op = ZF_ROG_DATA32_RD; return 1;
    }
    case ZF_ROG_DATA32_RD: {
        if (rp->result != FX_OK) return zf_rog_fail(st);
        const uint32_t cur = (uint32_t)rp->value[0];
        const ZfRawOgDataU32Patch *d = &zf_raw_og_data_u32_patches[st->idx];
        if (cur != d->orig_v && cur != d->new_v) return zf_rog_fail(st);
        if (cur == d->new_v) {
            const uint32_t n32 = (uint32_t)(sizeof(zf_raw_og_data_u32_patches) / sizeof(zf_raw_og_data_u32_patches[0]));
            if (++st->idx < n32) return 1;
            st->idx = 0u;
            zf_patch_u32_dram_begin(&st->p32, zf_raw_og_text_patches[0].va,
                                    zf_raw_og_text_patches[0].orig_w, zf_raw_og_text_patches[0].new_w);
            st->op = ZF_ROG_TEXT; return 1;
        }
        st->op = ZF_ROG_DATA32_WR; return 1;
    }
    case ZF_ROG_DATA32_WR:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        st->op = ZF_ROG_DATA32_CLN; return 1;
    case ZF_ROG_DATA32_CLN: {
        if (rp->result != FX_OK) return zf_rog_fail(st);
        const uint32_t n32 = (uint32_t)(sizeof(zf_raw_og_data_u32_patches) / sizeof(zf_raw_og_data_u32_patches[0]));
        if (++st->idx < n32) { st->op = ZF_ROG_DATA32_RD; return 1; }
        st->idx = 0u;
        zf_patch_u32_dram_begin(&st->p32, zf_raw_og_text_patches[0].va,
                                zf_raw_og_text_patches[0].orig_w, zf_raw_og_text_patches[0].new_w);
        st->op = ZF_ROG_TEXT; return 1;
    }
    case ZF_ROG_TEXT: {
        if (zf_patch_u32_dram_reply(&st->p32, rp)) return 1;
        if (!st->p32.ok) return zf_rog_fail(st);
        const uint32_t nt = (uint32_t)(sizeof(zf_raw_og_text_patches) / sizeof(zf_raw_og_text_patches[0]));
        if (++st->idx < nt) {
            zf_patch_u32_dram_begin(&st->p32, zf_raw_og_text_patches[st->idx].va,
                                    zf_raw_og_text_patches[st->idx].orig_w, zf_raw_og_text_patches[st->idx].new_w);
            return 1;
        }
        st->op = ZF_ROG_PUB_MAGIC; return 1;
    }
    case ZF_ROG_PUB_MAGIC:
        if (rp->result != FX_OK) return zf_rog_fail(st);
        st->op = ZF_ROG_PUB_REL_CLAIM; return 1;
    case ZF_ROG_PUB_REL_CLAIM:
        st->holding_claim = 0u;
        if (rp->result != FX_OK) { st->op = ZF_ROG_IDLE; return 0; }
        st->op = ZF_ROG_PUB_CLN; return 1;
    case ZF_ROG_PUB_CLN:
        if (rp->result != FX_OK) { st->op = ZF_ROG_IDLE; return 0; }
        st->ok = 1u;
        st->op = ZF_ROG_IDLE;
        return 0;
    case ZF_ROG_ABORT_REL_CLAIM:
        st->holding_claim = 0u;
        st->op = ZF_ROG_ABORT_CLN;
        return 1;
    case ZF_ROG_ABORT_CLN:
        st->op = ZF_ROG_IDLE;
        return 0;
    default:
        return zf_rog_fail(st);
    }
}

#endif /* ZF_RAW_OG_INIT_H */
