/* NLoader resident transport for the Nikon Zf C 3.01 zf-battery HUD.
 * Copyright (C) 2026 QHXWL for the reused HUD implementation. See NOTICE.md.
 */
#include "hud_config.h"
#include "fenestra_memory.h"
#include "../src/module.c"

enum {
    HUD_RAM = 1u,
    HUD_MEMORY,
    HUD_TASKS,
    HUD_MAILBOX,
    HUD_BUFFER
};

typedef uint64_t (*HudNativeCall)(uint64_t, uint64_t, uint64_t, uint64_t,
                                 uint64_t, uint64_t, uint64_t, uint64_t);

static FxServiceExchange hud_exchange;
/* The original GUI calls consume native addresses into this persistent block. */
static _Alignas(16) uint64_t hud_scratch[EL1_SCRATCH_BYTES / sizeof(uint64_t)];
static uint64_t task_result;
static uint32_t task_pending;

static _Atomic uint32_t wanted_enabled;
static _Atomic uint32_t status_sequence;
static _Atomic char live_status[BATTERY_HUD_STATUS_BYTES];

static void copy_native_ram(uint8_t *out, uint64_t address, uint32_t size)
{
    if (size == 4u && !(address & 3u)) {
        wr_u32(out, *(const volatile uint32_t *)(uintptr_t)address);
    } else if (size == 8u && !(address & 7u)) {
        wr_u64(out, *(const volatile uint64_t *)(uintptr_t)address);
    } else {
        const volatile uint8_t *in = (const volatile uint8_t *)(uintptr_t)address;
        for (uint32_t n = 0; n < size; ++n)
            out[n] = in[n];
    }
}

static FxResult hud_ram_read(const FxServiceRequest *request, FxServiceReply *reply)
{
    const uint64_t offset = request->arg[2];
    const uint64_t size = request->arg[3];
    if (request->bytes || offset >= ZF_RAM_APERTURE_BYTES ||
        !size || size > FX_SERVICE_BYTES ||
        !ram_aligned_ok(ZF_RAM_APERTURE_BASE + offset, (uint32_t)size, 0u))
        return FX_BOUNDS;
    copy_native_ram(reply->data, ZF_RAM_APERTURE_BASE + offset, (uint32_t)size);
    reply->bytes = (uint32_t)size;
    return FX_OK;
}

static FxResult hud_buffer(const FxServiceRequest *request, FxServiceReply *reply)
{
    FxMemoryRequest memory;
    if (request->bytes < sizeof(memory))
        return FX_ARGUMENT;
    memcpy(&memory, request->data, sizeof(memory));
    if (memory.handle != HUD_BUFFER || memory.offset > SCRATCH_FULL_BYTES ||
        memory.bytes > SCRATCH_FULL_BYTES - memory.offset)
        return FX_BOUNDS;
    uint8_t *buffer = (uint8_t *)hud_scratch + memory.offset;
    switch (request->arg[2]) {
    case FX_MEMORY_WRITE:
        if (request->bytes != sizeof(memory) + memory.bytes)
            return FX_ARGUMENT;
        memcpy(buffer, request->data + sizeof(memory), memory.bytes);
        return FX_OK;
    case FX_MEMORY_READ:
        if (request->bytes != sizeof(memory))
            return FX_ARGUMENT;
        memcpy(reply->data, buffer, memory.bytes);
        reply->bytes = memory.bytes;
        return FX_OK;
    default:
        return FX_CAPABILITY;
    }
}

static FxResult hud_publish_mailbox(const FxServiceRequest *request)
{
    FxMachineRequest field;
    if (request->arg[2] != FX_MACHINE_WRITE || request->bytes != sizeof(field))
        return FX_CAPABILITY;
    memcpy(&field, request->data, sizeof(field));
    if (field.bytes != sizeof(uint64_t) ||
        (field.address != el1_buf_addr + SCRATCH_ANCHOR_OFF &&
         field.address != el1_buf_addr + SCRATCH_MAILBOX_OFF))
        return FX_BOUNDS;
    __atomic_store_n((uint64_t *)(uintptr_t)field.address, field.value, __ATOMIC_RELEASE);
    return FX_OK;
}

static FxResult hud_native_task(const FxServiceRequest *request, FxServiceReply *reply)
{
    /* NLoader calls the HUD tick on original.ui, so posting a GUI micro-op
     * can execute it here. FETCH preserves the state machine's reply order. */
    switch (request->arg[2]) {
    case FX_TASK_POST: {
        FxTaskPost post;
        if (task_pending || request->bytes != sizeof(post))
            return FX_STATE;
        memcpy(&post, request->data, sizeof(post));
        if (post.call_bytes != 64u || !post.binding || post.binding > FN_COUNT)
            return FX_ARGUMENT;
        const HudNativeCall call =
            (HudNativeCall)(uintptr_t)FN_SPECS[post.binding - 1u].address;
        uint64_t args[8];
        memcpy(args, post.call, sizeof(args));
        task_result = call(args[0], args[1], args[2], args[3],
                           args[4], args[5], args[6], args[7]);
        task_pending = 1u;
        reply->value[0] = 1u;
        return FX_OK;
    }
    case FX_TASK_FETCH:
        if (!task_pending || request->arg[3] != 1u)
            return FX_STATE;
        reply->value[0] = 1u;
        reply->value[1] = FX_OK;
        reply->value[2] = task_result;
        task_pending = 0u;
        return FX_OK;
    default:
        return FX_CAPABILITY;
    }
}

static FxResult hud_request(const FxServiceRequest *request, FxServiceReply *reply)
{
    if (request->operation != FX_S_PLATFORM)
        return FX_CAPABILITY;
    if (request->arg[0] == FX_BIND_COPY && request->arg[1] == HUD_RAM)
        return hud_ram_read(request, reply);
    if (request->arg[0] != FX_BIND_CALL)
        return FX_CAPABILITY;

    switch (request->arg[1]) {
    case HUD_MEMORY: return hud_buffer(request, reply);
    case HUD_TASKS: return hud_native_task(request, reply);
    case HUD_MAILBOX: return hud_publish_mailbox(request);
    default: return FX_CAPABILITY;
    }
}

static void hud_status_update(void)
{
    char status[BATTERY_HUD_STATUS_BYTES] = {0};
    build_status_value_core(status, sizeof(status));
    __atomic_add_fetch(&status_sequence, 1u, __ATOMIC_SEQ_CST);
    for (uint32_t n = 0; n < sizeof(status); ++n)
        __atomic_store_n(&live_status[n], status[n], __ATOMIC_RELAXED);
    __atomic_add_fetch(&status_sequence, 1u, __ATOMIC_SEQ_CST);
}

static void hud_tick(uint64_t now_ms)
{
    FxServiceModule service = {
        .base = { .abi = FX_ABI, .bytes = sizeof(service) },
        .service_abi = FX_SERVICE_ABI,
        .generation = 1u,
        .time_ms = now_ms,
        .exchange = &hud_exchange,
        .event = FX_EVENT_TICK
    };
    if (stage == ST_IDLE && !client.pending) {
        const uint32_t on = __atomic_load_n(&wanted_enabled, __ATOMIC_ACQUIRE);
        if (on != enabled) {
            enabled = on;
            next_poll_ms = 0u;
        }
        if (now_ms < next_poll_ms)
            return;
    }

    /* Complete one bounded poll cycle. If the budget is reached, the next
     * native GUI turn resumes the pending request without spinning. */
    for (unsigned steps = 0; steps < 128u; ++steps) {
        fenestra_module_entry(&service);
        if (!client.pending)
            break;
        FxServiceReply *reply = &hud_exchange.reply;
        reply->bytes = 0u;
        for (unsigned n = 0; n < 4u; ++n)
            reply->value[n] = 0u;
        reply->result = hud_request(&hud_exchange.request, reply);
        reply->sequence = hud_exchange.request.sequence;
        /* Keep the two BatteryCheckService samples on separate GUI turns. */
        if (stage == ST_SAMPLE_1)
            break;
    }
    hud_status_update();
}

static void hud_prerender(void *surface)
{
    uint64_t obj = __atomic_load_n(&hud_scratch[SCRATCH_MAILBOX_OFF / 8u],
                                   __ATOMIC_ACQUIRE);
    const uintptr_t surface_address = (uintptr_t)surface;
    if (!ram_aligned_ok(obj, ZF_OBJ_PARENT_OFF + 8u, 7u) ||
        (surface_address != ZF_APPLV_LCD_SURFACE_ADDR &&
         surface_address != ZF_APPLV_HDMI_SURFACE_ADDR &&
         surface_address != ZF_APPLV_EVF_SURFACE_ADDR))
        return;

    /* Match the original pre-render semantics. Prove the current pool
     * still owns the object before touching it, and only re-dirty with
     * stock battery bars so alpha does not accumulate on steady frames. */
    const uint64_t page = *(const volatile uint64_t *)(uintptr_t)ZF_APPLV_PAGE_PTR_ADDR;
    if (!ram_aligned_ok(page, 80u, 7u))
        return;
    const uint64_t pool = *(const volatile uint64_t *)(uintptr_t)(page + ZF_APPLV_POOL_PTR_OFF);
    if (!ram_aligned_ok(pool, 24u, 7u) ||
        *(const volatile uint16_t *)(uintptr_t)pool != ZF_GUI_POOL_TOTAL_SLOTS ||
        *(const volatile uint16_t *)(uintptr_t)(pool + 4u) != ZF_GUI_POOL_GENERAL_SLOTS)
        return;
    const uint64_t slots = *(const volatile uint64_t *)(uintptr_t)(pool + 8u);
    const uint64_t slot = slots + ZF_GUI_POOL_OUR_SLOT * 8u;
    if (!ram_aligned_ok(slots, (ZF_GUI_POOL_OUR_SLOT + 1u) * 8u, 7u) ||
        *(const volatile uint64_t *)(uintptr_t)slot != obj)
        return;
    if (*(const volatile uint64_t *)(uintptr_t)(obj + ZF_OBJ_PARENT_OFF) != (uintptr_t)surface ||
        !*(const volatile uint8_t *)(uintptr_t)(obj + ZF_OBJ_VISIBLE_OFF))
        return;

    const uint64_t anchor = __atomic_load_n(&hud_scratch[SCRATCH_ANCHOR_OFF / 8u],
                                            __ATOMIC_ACQUIRE);
    if (ram_aligned_ok(anchor, ZF_OBJ_DIRTY_OFF + 1u, 7u) &&
        *(const volatile uint8_t *)(uintptr_t)(anchor + ZF_OBJ_DIRTY_OFF))
        *(volatile uint8_t *)(uintptr_t)(obj + ZF_OBJ_DIRTY_OFF) = 1u;
}

static int32_t hud_control(uint32_t op, int32_t value, char *status, uint32_t size)
{
    if (op == BATTERY_HUD_SET) {
        if (value != 0 && value != 1)
            return -NLR_API_EINVAL;
        __atomic_store_n(&wanted_enabled, (uint32_t)value, __ATOMIC_RELEASE);
        return value;
    }
    if (op != BATTERY_HUD_GET || !status || !size)
        return -NLR_API_EINVAL;
    const uint32_t count = size < BATTERY_HUD_STATUS_BYTES ? size : BATTERY_HUD_STATUS_BYTES;
    for (unsigned tries = 0; tries < 3u; ++tries) {
        const uint32_t before = __atomic_load_n(&status_sequence, __ATOMIC_SEQ_CST);
        if (before & 1u)
            continue;
        for (uint32_t n = 0; n + 1u < count; ++n)
            status[n] = __atomic_load_n(&live_status[n], __ATOMIC_RELAXED);
        status[count - 1u] = '\0';
        if (before == __atomic_load_n(&status_sequence, __ATOMIC_SEQ_CST))
            return (int32_t)__atomic_load_n(&wanted_enabled, __ATOMIC_ACQUIRE);
    }
    return -NLR_API_EBUSY;
}

int32_t nlr_extension_init(const struct nlr_api *api)
{
    if (!api || api->abi < BATTERY_HUD_ABI || !api->gui_resident_register)
        return -NLR_API_ENOSYS;

    for (uint32_t fn = 0; fn < FN_COUNT; ++fn) {
        const volatile uint8_t *code = (const volatile uint8_t *)(uintptr_t)FN_SPECS[fn].address;
        for (uint32_t n = 0; n < sizeof(FN_SPECS[fn].preimage); ++n)
            if (code[n] != FN_SPECS[fn].preimage[n])
                return -NLR_API_EIO;
        fn_handles[fn] = fn + 1u;
    }

    enabled = battery_config_read(api) != 0;
    wanted_enabled = enabled;
    ram_handle = HUD_RAM;
    mem_handle = HUD_MEMORY;
    tasks_handle = HUD_TASKS;
    mach_handle = HUD_MAILBOX;
    el1_buf_handle = HUD_BUFFER;
    el1_buf_addr = (uintptr_t)hud_scratch;
    /* The loader owns the pre-render hook. The renderer's mailbox simply
     * controls whether our callback is armed. No app writes the stock port. */
    port_hook_installed = 1u;
    startup_done = 1u;
    stage = ST_IDLE;
    hud_status_update();
    return api->gui_resident_register(hud_tick, hud_prerender, hud_control);
}
