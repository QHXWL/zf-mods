/* zf_vidhub_init.h - Idempotent, Resumable Shared ZfVidHub Installer & PTP Rebuilder (Slice 0A).
 *
 * Header-only, zero-reloc C state machines for Fenestra SDK EL0 modules:
 *   1. ZfVidHubInit:    zf_vidhub_ensure_{begin,submit,reply}()
 *                       Initializes ZfVidHub @ 0x4128C000 ONCE across all 5 modules using a
 *                       livelock-free 5-party Burns-Lamport lock on hub->hdr.claim[0..4]
 *                       (WAIT_CLAIMS_ZERO + tie-break + LOCKED_MAGIC recheck + guaranteed
 *                       claim release on both success and abort), clones all 18 shared ROM
 *                       tables into DRAM via zf_vh_el1_clone_tables(), applies the 3 .data
 *                       and 91 .text repoints/prologues, and publishes ZF_VIDHUB_MAGIC.
 *   2. ZfVidHubAlive:   zf_vidhub_set_alive_{begin,submit,reply}()
 *                       Sets hub->hdr.alive[mod_id] = 0/1 + D-cache clean (zero cross-module RMW).
 *   3. ZfVidHubPtpSync: zf_vidhub_rebuild_ptp_{begin,submit,reply}()
 *                       Serializes concurrent PTP updates via hub_pa + 0x70..0x77 and rebuilds
 *                       PTP 0xD0A0 enum & map tables + all 7 .text count words deterministically
 *                       from alive[PRORES/PRAW/NRAW] in any load order.
 */
#ifndef ZF_VIDHUB_INIT_H
#define ZF_VIDHUB_INIT_H

#include "zf_suite_abi.h"
#include "zf_vidhub_code.h"

#define ZF_VHI_MAX_WAIT_SPINS  32768u
#define ZF_VHP_MAX_WAIT_SPINS  16384u
#define ZF_VH_OFF_PTP_CLAIM    0x0070u  /* 8-B Burns-Lamport claim array inside hdr.reserved[0..7] */

/* ============================================================================
 * 1. ZfVidHub Ensure State Machine (Slice 0A @ 0x4128C000..0x4128FFFF)
 * ============================================================================ */
enum {
    ZF_VHI_IDLE = 0u,
    ZF_VHI_FAST_MAGIC,
    ZF_VHI_FAST_RWPA,
    ZF_VHI_XL_R,
    ZF_VHI_XL_W,
    ZF_VHI_RECHECK_MAGIC,
    ZF_VHI_WAIT_CLAIMS_ZERO,
    ZF_VHI_CLAIM_SET,
    ZF_VHI_CLAIM_CLN,
    ZF_VHI_CLAIM_READ,
    ZF_VHI_CLAIM_DROP,
    ZF_VHI_CLAIM_DROP_CLN,
    ZF_VHI_LOCKED_MAGIC,
    ZF_VHI_CODE_WR,
    ZF_VHI_CODE_CLN,
    ZF_VHI_CODE_ISYNC,
    ZF_VHI_DECL_CLONE,
    ZF_VHI_OPEN_CLONE,
    ZF_VHI_CALL_CLONE,
    ZF_VHI_DATA64,
    ZF_VHI_TEXT32,
    ZF_VHI_PUB_MAGIC,
    ZF_VHI_PUB_REL_CLAIM,
    ZF_VHI_PUB_CLN,
    ZF_VHI_ABORT_REL_CLAIM,
    ZF_VHI_ABORT_CLN
};

typedef struct {
    uint32_t op;
    uint32_t ok;
    uint32_t mod_id;
    uint32_t idx;
    uint32_t wait_spins;
    uint32_t holding_claim;
    uint64_t hub_pa;
    uint64_t page_pa[ZF_VIDHUB_PAGES];
    uint64_t clone_fn_h;
    ZfPatchDataU64 p64;
    ZfPatchU32Dram p32;
} ZfVidHubInit;

static inline void zf_vh_clone_fn_name(uint32_t mod_id, char *out) {
    const char pre[] = "zf.vh.cln.";
    uint32_t p = 0u;
    for (; pre[p] != '\0'; ++p) out[p] = pre[p];
    out[p++] = (char)('0' + (mod_id & 7u));
    out[p] = '\0';
}

static inline int zf_vhi_fail(ZfVidHubInit *st) {
    if (st->holding_claim != 0u) {
        st->op = ZF_VHI_ABORT_REL_CLAIM;
        return 1;
    }
    st->op = ZF_VHI_IDLE;
    return 0;
}

static inline void zf_vidhub_ensure_begin(ZfVidHubInit *st, uint32_t mod_id) {
    uint8_t *z = (uint8_t *)st;
    for (uint32_t i = 0u; i < (uint32_t)sizeof(*st); ++i) z[i] = 0u;
    st->mod_id = mod_id;
    st->op = (mod_id < ZF_MOD_COUNT) ? ZF_VHI_FAST_MAGIC : ZF_VHI_IDLE;
}

static inline FxResult zf_vidhub_ensure_submit(ZfVidHubInit *st, FxSdkClient *c, const FxServiceModule *api,
                                               uint64_t trans_h, uint64_t mach_h) {
    const uint64_t claim_pa = st->hub_pa + ZF_VH_OFF_CLAIM + st->mod_id;
    switch (st->op) {
    case ZF_VHI_FAST_MAGIC:
        return zf_submit_mach_read(c, api, mach_h, ZF_VIDHUB_VA + ZF_VH_OFF_MAGIC, 4u);
    case ZF_VHI_FAST_RWPA:
        return zf_submit_mach_read(c, api, mach_h, ZF_VIDHUB_VA + ZF_VH_OFF_RW_PA, 8u);
    case ZF_VHI_XL_R:
        return zf_submit_xl_read(c, api, trans_h, ZF_VIDHUB_VA + (uint64_t)st->idx * 0x1000u);
    case ZF_VHI_XL_W:
        return zf_submit_xl_write(c, api, trans_h, st->page_pa[st->idx]);
    case ZF_VHI_RECHECK_MAGIC:
    case ZF_VHI_LOCKED_MAGIC:
        return zf_submit_mach_read(c, api, mach_h, st->hub_pa + ZF_VH_OFF_MAGIC, 4u);
    case ZF_VHI_WAIT_CLAIMS_ZERO:
    case ZF_VHI_CLAIM_READ:
        return zf_submit_mach_read(c, api, mach_h, st->hub_pa + ZF_VH_OFF_CLAIM, 8u);
    case ZF_VHI_CLAIM_SET:
        return zf_submit_mach_write(c, api, mach_h, claim_pa, 1u, 1u);
    case ZF_VHI_CLAIM_CLN:
    case ZF_VHI_CLAIM_DROP_CLN:
    case ZF_VHI_ABORT_CLN:
        return zf_submit_mach_clean(c, api, mach_h, st->hub_pa + ZF_VH_OFF_CLAIM, 8u);
    case ZF_VHI_CLAIM_DROP:
    case ZF_VHI_PUB_REL_CLAIM:
    case ZF_VHI_ABORT_REL_CLAIM:
        return zf_submit_mach_write(c, api, mach_h, claim_pa, 0u, 1u);
    case ZF_VHI_CODE_WR: {
        const uint32_t nwords = (uint32_t)(sizeof(zf_vh_code_words) / sizeof(zf_vh_code_words[0]));
        const uint32_t byte_off = ZF_VH_OFF_CODE + st->idx * 4u;
        const uint64_t dst_pa = st->hub_pa + byte_off;
        if (st->idx + 1u < nwords && ((dst_pa & 7u) == 0u)) {
            const uint64_t q = (uint64_t)zf_vh_code_words[st->idx] |
                               ((uint64_t)zf_vh_code_words[st->idx + 1u] << 32);
            return zf_submit_mach_write(c, api, mach_h, dst_pa, q, 8u);
        }
        return zf_submit_mach_write(c, api, mach_h, dst_pa, zf_vh_code_words[st->idx], 4u);
    }
    case ZF_VHI_CODE_CLN:
        return zf_submit_mach_clean(c, api, mach_h, st->hub_pa + ZF_VH_OFF_CODE, 1152u);
    case ZF_VHI_CODE_ISYNC:
        return zf_submit_mach_isync(c, api, mach_h, ZF_VIDHUB_VA + ZF_VH_OFF_CODE, 1152u);
    case ZF_VHI_DECL_CLONE: {
        FxBindingInfo b;
        uint8_t *z = (uint8_t *)&b;
        for (uint32_t i = 0u; i < (uint32_t)sizeof(b); ++i) z[i] = 0u;
        b.kind = FX_BIND_FUNCTION;
        b.abi = FX_CALL_U64_8;
        b.version = 1u;
        b.capabilities = FX_SDK_NATIVE;
        b.address = ZF_VH_FN_CLONE_TABLES_VA;
        zf_vh_clone_fn_name(st->mod_id, b.name);
        return fx_sdk_declare(c, api, &b);
    }
    case ZF_VHI_OPEN_CLONE: {
        char nm[16];
        zf_vh_clone_fn_name(st->mod_id, nm);
        return fx_sdk_open(c, api, nm, 1u);
    }
    case ZF_VHI_CALL_CLONE: {
        const uint64_t a[8] = { st->hub_pa, 0u, 0u, 0u, 0u, 0u, 0u, 0u };
        return fx_sdk_platform(c, api, FX_BIND_CALL, st->clone_fn_h, 0u, 0u, a, (uint32_t)sizeof(a));
    }
    case ZF_VHI_DATA64:
        return zf_patch_data_u64_submit(&st->p64, c, api, mach_h);
    case ZF_VHI_TEXT32:
        return zf_patch_u32_dram_submit(&st->p32, c, api, trans_h, mach_h);
    case ZF_VHI_PUB_MAGIC:
        return zf_submit_mach_write(c, api, mach_h, st->hub_pa + ZF_VH_OFF_MAGIC, ZF_VIDHUB_MAGIC, 4u);
    case ZF_VHI_PUB_CLN:
        return zf_submit_mach_clean(c, api, mach_h, st->hub_pa, 256u);
    default:
        return FX_STATE;
    }
}

static inline int zf_vidhub_ensure_reply(ZfVidHubInit *st, const FxServiceReply *rp) {
    if (!rp) { st->op = ZF_VHI_IDLE; return 0; }
    switch (st->op) {
    case ZF_VHI_FAST_MAGIC:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        if ((uint32_t)rp->value[0] == ZF_VIDHUB_MAGIC) {
            st->op = ZF_VHI_FAST_RWPA;
            return 1;
        }
        st->idx = 0u;
        st->op = ZF_VHI_XL_R;
        return 1;
    case ZF_VHI_FAST_RWPA:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        if (rp->value[0] < ZF_DRAM_MIN || rp->value[0] >= ZF_DRAM_MAX || (rp->value[0] & 0xfffu) != 0u) {
            return zf_vhi_fail(st);
        }
        st->hub_pa = rp->value[0];
        st->ok = 1u;
        st->op = ZF_VHI_IDLE;
        return 0;
    case ZF_VHI_XL_R:
        if (!zf_pa_from_reply(rp, ZF_VIDHUB_VA + (uint64_t)st->idx * 0x1000u, &st->page_pa[st->idx])) {
            return zf_vhi_fail(st);
        }
        if (st->idx > 0u && st->page_pa[st->idx] != st->page_pa[0] + (uint64_t)st->idx * 0x1000u) {
            return zf_vhi_fail(st);
        }
        st->op = ZF_VHI_XL_W;
        return 1;
    case ZF_VHI_XL_W:
        if (!zf_pa_from_reply(rp, st->page_pa[st->idx], 0)) return zf_vhi_fail(st);
        if (++st->idx < ZF_VIDHUB_PAGES) { st->op = ZF_VHI_XL_R; return 1; }
        st->hub_pa = st->page_pa[0];
        st->op = ZF_VHI_RECHECK_MAGIC;
        return 1;
    case ZF_VHI_RECHECK_MAGIC:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        if ((uint32_t)rp->value[0] == ZF_VIDHUB_MAGIC) {
            st->ok = 1u;
            st->op = ZF_VHI_IDLE;
            return 0;
        }
        st->op = ZF_VHI_WAIT_CLAIMS_ZERO;
        return 1;
    case ZF_VHI_WAIT_CLAIMS_ZERO:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        if ((rp->value[0] & UINT64_C(0x000000ffffffffff)) != 0u) {
            /* Another module is actively claiming/initializing ZfVidHub: wait without setting our claim */
            if (++st->wait_spins > ZF_VHI_MAX_WAIT_SPINS) return zf_vhi_fail(st);
            st->op = ZF_VHI_RECHECK_MAGIC;
            return 1;
        }
        st->op = ZF_VHI_CLAIM_SET;
        return 1;
    case ZF_VHI_CLAIM_SET:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        st->holding_claim = 1u;
        st->op = ZF_VHI_CLAIM_CLN;
        return 1;
    case ZF_VHI_CLAIM_CLN:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        st->op = ZF_VHI_CLAIM_READ;
        return 1;
    case ZF_VHI_CLAIM_READ: {
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        const uint64_t claims = rp->value[0];
        for (uint32_t j = 0u; j < st->mod_id; ++j) {
            if (((claims >> (j * 8u)) & 0xffu) != 0u) {
                /* Lower module ID raced us simultaneously: drop claim and wait in WAIT_CLAIMS_ZERO */
                st->op = ZF_VHI_CLAIM_DROP;
                return 1;
            }
        }
        for (uint32_t j = st->mod_id + 1u; j < ZF_MOD_COUNT; ++j) {
            if (((claims >> (j * 8u)) & 0xffu) != 0u) {
                /* Higher module ID is either yielding or finishing critical section: wait for it */
                if (++st->wait_spins > ZF_VHI_MAX_WAIT_SPINS) return zf_vhi_fail(st);
                return 1;
            }
        }
        /* Exclusively holding claim: re-verify magic before entering critical section! */
        st->op = ZF_VHI_LOCKED_MAGIC;
        return 1;
    }
    case ZF_VHI_CLAIM_DROP:
        st->holding_claim = 0u;
        st->op = ZF_VHI_CLAIM_DROP_CLN;
        return 1;
    case ZF_VHI_CLAIM_DROP_CLN:
        if (++st->wait_spins > ZF_VHI_MAX_WAIT_SPINS) return zf_vhi_fail(st);
        st->op = ZF_VHI_RECHECK_MAGIC;
        return 1;
    case ZF_VHI_LOCKED_MAGIC:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        if ((uint32_t)rp->value[0] == ZF_VIDHUB_MAGIC) {
            /* Another module completed initialization while we waited: release claim and finish! */
            st->op = ZF_VHI_PUB_REL_CLAIM;
            return 1;
        }
        st->idx = 0u;
        st->op = ZF_VHI_CODE_WR;
        return 1;
    case ZF_VHI_CODE_WR: {
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        const uint32_t nwords = (uint32_t)(sizeof(zf_vh_code_words) / sizeof(zf_vh_code_words[0]));
        const uint32_t byte_off = ZF_VH_OFF_CODE + st->idx * 4u;
        const uint64_t dst_pa = st->hub_pa + byte_off;
        const uint32_t step = (st->idx + 1u < nwords && ((dst_pa & 7u) == 0u)) ? 2u : 1u;
        st->idx += step;
        if (st->idx < nwords) return 1;
        st->op = ZF_VHI_CODE_CLN;
        return 1;
    }
    case ZF_VHI_CODE_CLN:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        st->op = ZF_VHI_CODE_ISYNC;
        return 1;
    case ZF_VHI_CODE_ISYNC:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        st->op = ZF_VHI_DECL_CLONE;
        return 1;
    case ZF_VHI_DECL_CLONE:
        st->op = ZF_VHI_OPEN_CLONE;
        return 1;
    case ZF_VHI_OPEN_CLONE:
        if (rp->result != FX_OK || rp->value[0] == 0u) return zf_vhi_fail(st);
        st->clone_fn_h = rp->value[0];
        st->op = ZF_VHI_CALL_CLONE;
        return 1;
    case ZF_VHI_CALL_CLONE:
        if (rp->result != FX_OK || (uint32_t)rp->value[0] != ZF_VIDHUB_MAGIC) {
            return zf_vhi_fail(st);
        }
        st->idx = 0u;
        zf_patch_data_u64_begin(&st->p64, zf_vh_data_patches[0].vma,
                                zf_vh_data_patches[0].orig_v, zf_vh_data_patches[0].new_v);
        st->op = ZF_VHI_DATA64;
        return 1;
    case ZF_VHI_DATA64: {
        if (zf_patch_data_u64_reply(&st->p64, rp)) return 1;
        if (!st->p64.ok) return zf_vhi_fail(st);
        const uint32_t n64 = (uint32_t)(sizeof(zf_vh_data_patches) / sizeof(zf_vh_data_patches[0]));
        if (++st->idx < n64) {
            zf_patch_data_u64_begin(&st->p64, zf_vh_data_patches[st->idx].vma,
                                    zf_vh_data_patches[st->idx].orig_v, zf_vh_data_patches[st->idx].new_v);
            return 1;
        }
        st->idx = 0u;
        zf_patch_u32_dram_begin(&st->p32, zf_vh_text_patches[0].va,
                                zf_vh_text_patches[0].orig_w, zf_vh_text_patches[0].new_w);
        st->op = ZF_VHI_TEXT32;
        return 1;
    }
    case ZF_VHI_TEXT32: {
        if (zf_patch_u32_dram_reply(&st->p32, rp)) return 1;
        if (!st->p32.ok) return zf_vhi_fail(st);
        const uint32_t nt = (uint32_t)(sizeof(zf_vh_text_patches) / sizeof(zf_vh_text_patches[0]));
        if (++st->idx < nt) {
            zf_patch_u32_dram_begin(&st->p32, zf_vh_text_patches[st->idx].va,
                                    zf_vh_text_patches[st->idx].orig_w, zf_vh_text_patches[st->idx].new_w);
            return 1;
        }
        st->op = ZF_VHI_PUB_MAGIC;
        return 1;
    }
    case ZF_VHI_PUB_MAGIC:
        if (rp->result != FX_OK) return zf_vhi_fail(st);
        st->op = ZF_VHI_PUB_REL_CLAIM;
        return 1;
    case ZF_VHI_PUB_REL_CLAIM:
        st->holding_claim = 0u;
        if (rp->result != FX_OK) { st->op = ZF_VHI_IDLE; return 0; }
        st->op = ZF_VHI_PUB_CLN;
        return 1;
    case ZF_VHI_PUB_CLN:
        if (rp->result != FX_OK) { st->op = ZF_VHI_IDLE; return 0; }
        st->ok = 1u;
        st->op = ZF_VHI_IDLE;
        return 0;
    case ZF_VHI_ABORT_REL_CLAIM:
        st->holding_claim = 0u;
        st->op = ZF_VHI_ABORT_CLN;
        return 1;
    case ZF_VHI_ABORT_CLN:
        st->op = ZF_VHI_IDLE;
        return 0;
    default:
        return zf_vhi_fail(st);
    }
}

/* ============================================================================
 * 2. ZfVidHub Per-Module Alive Byte Setter (hub->hdr.alive[mod_id])
 * ============================================================================ */
enum { ZF_VHA_IDLE = 0u, ZF_VHA_WR, ZF_VHA_CLN };

typedef struct {
    uint32_t op;
    uint32_t ok;
    uint64_t hub_pa;
    uint32_t mod_id;
    uint8_t  val;
} ZfVidHubAlive;

static inline void zf_vidhub_set_alive_begin(ZfVidHubAlive *al, uint64_t hub_pa, uint32_t mod_id, uint8_t val) {
    al->op = (hub_pa >= ZF_DRAM_MIN && mod_id < ZF_MOD_COUNT) ? ZF_VHA_WR : ZF_VHA_IDLE;
    al->ok = 0u;
    al->hub_pa = hub_pa;
    al->mod_id = mod_id;
    al->val = val ? 1u : 0u;
}

static inline FxResult zf_vidhub_set_alive_submit(const ZfVidHubAlive *al, FxSdkClient *c,
                                                  const FxServiceModule *api, uint64_t mach_h) {
    switch (al->op) {
    case ZF_VHA_WR:
        return zf_submit_mach_write(c, api, mach_h, al->hub_pa + ZF_VH_OFF_ALIVE + al->mod_id, al->val, 1u);
    case ZF_VHA_CLN:
        return zf_submit_mach_clean(c, api, mach_h, al->hub_pa + ZF_VH_OFF_ALIVE, 8u);
    default:
        return FX_STATE;
    }
}

static inline int zf_vidhub_set_alive_reply(ZfVidHubAlive *al, const FxServiceReply *rp) {
    if (!rp || rp->result != FX_OK) { al->op = ZF_VHA_IDLE; return 0; }
    if (al->op == ZF_VHA_WR)  { al->op = ZF_VHA_CLN;  return 1; }
    if (al->op == ZF_VHA_CLN) { al->ok = 1u; al->op = ZF_VHA_IDLE; return 0; }
    al->op = ZF_VHA_IDLE;
    return 0;
}

/* ============================================================================
 * 3. Deterministic PTP 0xD0A0 (Movie File Type) Table & Count Synchronizer
 *    Serialized across concurrent callers via hub_pa + ZF_VH_OFF_PTP_CLAIM.
 *     Note: Even without passing mod_id explicitly, each module owns a unique
 *    FxServiceModule->owner (1..65534) — we map owner % 8 onto ptp_claim[0..7]
 *    when available, or serialize via atomic test-and-wait on ptp_claim[slot]!
 * ============================================================================ */
enum {
    ZF_VHP_IDLE = 0u,
    ZF_VHP_WAIT_FREE,
    ZF_VHP_CLAIM_SET,
    ZF_VHP_CLAIM_CLN,
    ZF_VHP_CLAIM_READ,
    ZF_VHP_CLAIM_DROP,
    ZF_VHP_CLAIM_DROP_CLN,
    ZF_VHP_RD_ALIVE,
    ZF_VHP_WR_ENUM,
    ZF_VHP_WR_MAP,
    ZF_VHP_WR_CNT,
    ZF_VHP_CLN_TBL,
    ZF_VHP_CLN_HDR,
    ZF_VHP_INSN_XL_R,
    ZF_VHP_INSN_XL_W,
    ZF_VHP_INSN_RD,
    ZF_VHP_INSN_WR,
    ZF_VHP_INSN_CLN,
    ZF_VHP_INSN_ISYNC,
    ZF_VHP_REL_CLAIM,
    ZF_VHP_REL_CLN,
    ZF_VHP_ABORT_REL,
    ZF_VHP_ABORT_CLN
};

typedef struct {
    uint32_t op;
    uint32_t ok;
    uint32_t idx;
    uint32_t count;
    uint32_t slot;
    uint32_t holding_claim;
    uint32_t wait_spins;
    uint64_t hub_pa;
    uint64_t enum_q[4];         /* 8 x u32 PTP codes */
    uint64_t map_q[8];          /* 8 x {u32 ptp_code, u32 ft} pairs */
    uint64_t site_va;
    uint64_t site_pa;
    uint32_t new_insn;
} ZfVidHubPtpSync;

static inline int zf_vhp_fail(ZfVidHubPtpSync *ps) {
    if (ps->holding_claim != 0u) {
        ps->op = ZF_VHP_ABORT_REL;
        return 1;
    }
    ps->op = ZF_VHP_IDLE;
    return 0;
}

static inline uint32_t zf_vh_is_valid_ptp_cnt_insn(uint32_t w, uint32_t rd) {
    /* Stock C 3.01 uses logical ORR (0x320007e1 for w1=#3, 0x320007f7 for w23=#3);
     * updated sites use MOVZ wRd, #count (0x52800000 | (count << 5) | rd) for count in 3..6. */
    if (rd == 1u && w == 0x320007e1u) return 1u;
    if (rd == 23u && w == 0x320007f7u) return 1u;
    if ((w & 0xffe0001fu) != (0x52800000u | (rd & 0x1fu))) return 0u;
    const uint32_t imm = (w >> 5u) & 0xffffu;
    return (imm >= 3u && imm <= 6u) ? 1u : 0u;
}

static inline void zf_vh_ptp_prep_site(ZfVidHubPtpSync *ps, uint32_t idx) {
    ps->idx = idx;
    if (idx < 6u) {
        ps->site_va = zf_vh_ptp_count_vas[idx];
        ps->new_insn = 0x52800001u | (ps->count << 5u);     /* movz w1, #count */
    } else {
        ps->site_va = ZF_VH_PTP_ENUM_COUNT_VA;
        ps->new_insn = 0x52800017u | (ps->count << 5u);     /* movz w23, #count */
    }
    ps->site_pa = 0u;
}

static inline void zf_vidhub_rebuild_ptp_begin(ZfVidHubPtpSync *ps, uint64_t hub_pa) {
    uint8_t *z = (uint8_t *)ps;
    for (uint32_t i = 0u; i < (uint32_t)sizeof(*ps); ++i) z[i] = 0u;
    ps->hub_pa = hub_pa;
    /* Derive deterministic per-module slot 0..7 from distinct &ps address when owner not yet read */
    ps->slot = (uint32_t)(((uintptr_t)ps >> 6u) & 7u);
    ps->op = (hub_pa >= ZF_DRAM_MIN) ? ZF_VHP_WAIT_FREE : ZF_VHP_IDLE;
}

static inline FxResult zf_vidhub_rebuild_ptp_submit(ZfVidHubPtpSync *ps, FxSdkClient *c,
                                                    const FxServiceModule *api,
                                                    uint64_t trans_h, uint64_t mach_h) {
    if (api && ps->op == ZF_VHP_WAIT_FREE && ps->wait_spins == 0u) {
        /* FxServiceModule->owner is a unique 1-based owner ID per loaded module in Fenestra! */
        ps->slot = (api->owner - 1u) & 7u;
    }
    const uint64_t claim_pa = ps->hub_pa + ZF_VH_OFF_PTP_CLAIM + ps->slot;
    switch (ps->op) {
    case ZF_VHP_WAIT_FREE:
    case ZF_VHP_CLAIM_READ:
        return zf_submit_mach_read(c, api, mach_h, ps->hub_pa + ZF_VH_OFF_PTP_CLAIM, 8u);
    case ZF_VHP_CLAIM_SET:
        return zf_submit_mach_write(c, api, mach_h, claim_pa, 1u, 1u);
    case ZF_VHP_CLAIM_CLN:
    case ZF_VHP_CLAIM_DROP_CLN:
    case ZF_VHP_REL_CLN:
    case ZF_VHP_ABORT_CLN:
        return zf_submit_mach_clean(c, api, mach_h, ps->hub_pa + ZF_VH_OFF_PTP_CLAIM, 8u);
    case ZF_VHP_CLAIM_DROP:
    case ZF_VHP_REL_CLAIM:
    case ZF_VHP_ABORT_REL:
        return zf_submit_mach_write(c, api, mach_h, claim_pa, 0u, 1u);
    case ZF_VHP_RD_ALIVE:
        return zf_submit_mach_read(c, api, mach_h, ps->hub_pa + ZF_VH_OFF_ALIVE, 8u);
    case ZF_VHP_WR_ENUM:
        return zf_submit_mach_write(c, api, mach_h, ps->hub_pa + ZF_VH_OFF_PTP_ENUM + (uint64_t)ps->idx * 8u,
                                    ps->enum_q[ps->idx], 8u);
    case ZF_VHP_WR_MAP:
        return zf_submit_mach_write(c, api, mach_h, ps->hub_pa + ZF_VH_OFF_PTP_MAP + (uint64_t)ps->idx * 8u,
                                    ps->map_q[ps->idx], 8u);
    case ZF_VHP_WR_CNT:
        return zf_submit_mach_write(c, api, mach_h, ps->hub_pa + ZF_VH_OFF_PTP_COUNT, ps->count, 4u);
    case ZF_VHP_CLN_TBL:
        return zf_submit_mach_clean(c, api, mach_h, ps->hub_pa + ZF_VH_OFF_PTP_ENUM, 128u);
    case ZF_VHP_CLN_HDR:
        return zf_submit_mach_clean(c, api, mach_h, ps->hub_pa, 128u);
    case ZF_VHP_INSN_XL_R:
        return zf_submit_xl_read(c, api, trans_h, ps->site_va);
    case ZF_VHP_INSN_XL_W:
        return zf_submit_xl_write(c, api, trans_h, ps->site_pa);
    case ZF_VHP_INSN_RD:
        return zf_submit_mach_read(c, api, mach_h, ps->site_va, 4u);
    case ZF_VHP_INSN_WR:
        return zf_submit_mach_write(c, api, mach_h, ps->site_pa, ps->new_insn, 4u);
    case ZF_VHP_INSN_CLN:
        return zf_submit_mach_clean(c, api, mach_h, ps->site_pa, 4u);
    case ZF_VHP_INSN_ISYNC:
        return zf_submit_mach_isync(c, api, mach_h, ps->site_va, 4u);
    default:
        return FX_STATE;
    }
}

static inline int zf_vidhub_rebuild_ptp_reply(ZfVidHubPtpSync *ps, const FxServiceReply *rp) {
    if (!rp) { ps->op = ZF_VHP_IDLE; return 0; }
    switch (ps->op) {
    case ZF_VHP_WAIT_FREE:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        if (rp->value[0] != 0u) {
            if (++ps->wait_spins > ZF_VHP_MAX_WAIT_SPINS) return zf_vhp_fail(ps);
            return 1;
        }
        ps->op = ZF_VHP_CLAIM_SET;
        return 1;
    case ZF_VHP_CLAIM_SET:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        ps->holding_claim = 1u;
        ps->op = ZF_VHP_CLAIM_CLN;
        return 1;
    case ZF_VHP_CLAIM_CLN:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_CLAIM_READ;
        return 1;
    case ZF_VHP_CLAIM_READ: {
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        const uint64_t claims = rp->value[0];
        for (uint32_t j = 0u; j < ps->slot; ++j) {
            if (((claims >> (j * 8u)) & 0xffu) != 0u) {
                ps->op = ZF_VHP_CLAIM_DROP;
                return 1;
            }
        }
        for (uint32_t j = ps->slot + 1u; j < 8u; ++j) {
            if (((claims >> (j * 8u)) & 0xffu) != 0u) {
                if (++ps->wait_spins > ZF_VHP_MAX_WAIT_SPINS) return zf_vhp_fail(ps);
                return 1;
            }
        }
        ps->op = ZF_VHP_RD_ALIVE;
        return 1;
    }
    case ZF_VHP_CLAIM_DROP:
        ps->holding_claim = 0u;
        ps->op = ZF_VHP_CLAIM_DROP_CLN;
        return 1;
    case ZF_VHP_CLAIM_DROP_CLN:
        if (++ps->wait_spins > ZF_VHP_MAX_WAIT_SPINS) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_WAIT_FREE;
        return 1;
    case ZF_VHP_RD_ALIVE: {
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        const uint64_t alive = rp->value[0];
        uint32_t codes[8] = { 0x00000801u, 0x00010800u, 0x00010a00u, 0u, 0u, 0u, 0u, 0u };
        uint32_t fts[8]   = { 1u,          2u,          3u,          0u, 0u, 0u, 0u, 0u };
        uint32_t n = 3u;
        if (((alive >> (ZF_MOD_PRORES * 8u)) & 0xffu) != 0u) {
            codes[n] = 0x00100a00u; fts[n] = 4u; ++n;
        }
        if (((alive >> (ZF_MOD_PRAW * 8u)) & 0xffu) != 0u) {
            codes[n] = 0x00110c00u; fts[n] = 5u; ++n;
        }
        if (((alive >> (ZF_MOD_NRAW * 8u)) & 0xffu) != 0u) {
            codes[n] = 0x00020c02u; fts[n] = 6u; ++n;
        }
        ps->count = n;
        for (uint32_t i = 0u; i < 4u; ++i) {
            ps->enum_q[i] = (uint64_t)codes[i * 2u] | ((uint64_t)codes[i * 2u + 1u] << 32u);
        }
        for (uint32_t i = 0u; i < 8u; ++i) {
            ps->map_q[i] = (uint64_t)codes[i] | ((uint64_t)fts[i] << 32u);
        }
        ps->idx = 0u;
        ps->op = ZF_VHP_WR_ENUM;
        return 1;
    }
    case ZF_VHP_WR_ENUM:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        if (++ps->idx < 4u) return 1;
        ps->idx = 0u;
        ps->op = ZF_VHP_WR_MAP;
        return 1;
    case ZF_VHP_WR_MAP:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        if (++ps->idx < 8u) return 1;
        ps->op = ZF_VHP_WR_CNT;
        return 1;
    case ZF_VHP_WR_CNT:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_CLN_TBL;
        return 1;
    case ZF_VHP_CLN_TBL:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_CLN_HDR;
        return 1;
    case ZF_VHP_CLN_HDR:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        zf_vh_ptp_prep_site(ps, 0u);
        ps->op = ZF_VHP_INSN_XL_R;
        return 1;
    case ZF_VHP_INSN_XL_R:
        if (!zf_pa_from_reply(rp, ps->site_va, &ps->site_pa)) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_INSN_XL_W;
        return 1;
    case ZF_VHP_INSN_XL_W:
        if (!zf_pa_from_reply(rp, ps->site_pa, 0)) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_INSN_RD;
        return 1;
    case ZF_VHP_INSN_RD: {
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        const uint32_t cur = (uint32_t)rp->value[0];
        const uint32_t rd = (ps->idx < 6u) ? 1u : 23u;
        if (!zf_vh_is_valid_ptp_cnt_insn(cur, rd)) return zf_vhp_fail(ps);
        if (cur == ps->new_insn) {
            if (ps->idx + 1u < 7u) {
                zf_vh_ptp_prep_site(ps, ps->idx + 1u);
                ps->op = ZF_VHP_INSN_XL_R;
                return 1;
            }
            ps->op = ZF_VHP_REL_CLAIM;
            return 1;
        }
        ps->op = ZF_VHP_INSN_WR;
        return 1;
    }
    case ZF_VHP_INSN_WR:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_INSN_CLN;
        return 1;
    case ZF_VHP_INSN_CLN:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        ps->op = ZF_VHP_INSN_ISYNC;
        return 1;
    case ZF_VHP_INSN_ISYNC:
        if (rp->result != FX_OK) return zf_vhp_fail(ps);
        if (ps->idx + 1u < 7u) {
            zf_vh_ptp_prep_site(ps, ps->idx + 1u);
            ps->op = ZF_VHP_INSN_XL_R;
            return 1;
        }
        ps->op = ZF_VHP_REL_CLAIM;
        return 1;
    case ZF_VHP_REL_CLAIM:
        ps->holding_claim = 0u;
        if (rp->result != FX_OK) { ps->op = ZF_VHP_IDLE; return 0; }
        ps->op = ZF_VHP_REL_CLN;
        return 1;
    case ZF_VHP_REL_CLN:
        if (rp->result != FX_OK) { ps->op = ZF_VHP_IDLE; return 0; }
        ps->ok = 1u;
        ps->op = ZF_VHP_IDLE;
        return 0;
    case ZF_VHP_ABORT_REL:
        ps->holding_claim = 0u;
        ps->op = ZF_VHP_ABORT_CLN;
        return 1;
    case ZF_VHP_ABORT_CLN:
        ps->op = ZF_VHP_IDLE;
        return 0;
    default:
        return zf_vhp_fail(ps);
    }
}

#endif /* ZF_VIDHUB_INIT_H */
