#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <gdk/gdkwayland.h>
#include <wayland-client.h>

#include "dwl-ipc-client.h"

typedef void (*Frame)(uint32_t, uint32_t, uint32_t, uint32_t,
                     const char *, const char *);

struct bar_output {
    struct zdwl_ipc_output_v2 *ipc;
    Frame frame;
    uint32_t selected, occupied, urgent, active, layout;
    char *symbol, *title;
};

static struct zdwl_ipc_manager_v2 *manager;
static uint32_t tag_count, layout_count;

static void manager_tags(void *data, struct zdwl_ipc_manager_v2 *ipc, uint32_t count)
{
    tag_count = count;
}

static void manager_layout(void *data, struct zdwl_ipc_manager_v2 *ipc, const char *name)
{
    layout_count++;
}

static const struct zdwl_ipc_manager_v2_listener manager_listener = {
    .tags = manager_tags,
    .layout = manager_layout,
};

static void registry_global(void *data, struct wl_registry *registry, uint32_t name,
                            const char *interface, uint32_t version)
{
    if (strcmp(interface, zdwl_ipc_manager_v2_interface.name) == 0) {
        manager = wl_registry_bind(registry, name, &zdwl_ipc_manager_v2_interface, 1);
        zdwl_ipc_manager_v2_add_listener(manager, &manager_listener, NULL);
    }
}

static void registry_remove(void *data, struct wl_registry *registry, uint32_t name) {}

static const struct wl_registry_listener registry_listener = {
    .global = registry_global,
    .global_remove = registry_remove,
};

uint32_t bar_init(GdkDisplay *display)
{
    struct wl_display *wl_display = gdk_wayland_display_get_wl_display(display);
    struct wl_registry *registry = wl_display_get_registry(wl_display);
    wl_registry_add_listener(registry, &registry_listener, NULL);
    int result = wl_display_roundtrip(wl_display);
    wl_registry_destroy(registry);
    if (result < 0 || !manager || wl_display_roundtrip(wl_display) < 0)
        return 0;
    return tag_count;
}

static void output_toggle(void *data, struct zdwl_ipc_output_v2 *ipc) {}

static void output_active(void *data, struct zdwl_ipc_output_v2 *ipc, uint32_t active)
{
    struct bar_output *output = data;
    output->active = active;
}

static uint32_t update_bit(uint32_t mask, uint32_t bit, int enabled)
{
    return enabled ? mask | bit : mask & ~bit;
}

static void output_tag(void *data, struct zdwl_ipc_output_v2 *ipc,
                       uint32_t tag, uint32_t state, uint32_t clients, uint32_t focused)
{
    struct bar_output *output = data;
    if (tag >= 32)
        return;
    uint32_t bit = 1u << tag;
    output->selected = update_bit(output->selected, bit, state & ZDWL_IPC_OUTPUT_V2_TAG_STATE_ACTIVE);
    output->occupied = update_bit(output->occupied, bit, clients != 0);
    output->urgent = update_bit(output->urgent, bit, state & ZDWL_IPC_OUTPUT_V2_TAG_STATE_URGENT);
}

static void output_layout(void *data, struct zdwl_ipc_output_v2 *ipc, uint32_t layout)
{
    struct bar_output *output = data;
    output->layout = layout;
}

static void output_title(void *data, struct zdwl_ipc_output_v2 *ipc, const char *title)
{
    struct bar_output *output = data;
    free(output->title);
    output->title = strdup(title);
}

static void output_appid(void *data, struct zdwl_ipc_output_v2 *ipc, const char *appid) {}

static void output_symbol(void *data, struct zdwl_ipc_output_v2 *ipc, const char *symbol)
{
    struct bar_output *output = data;
    free(output->symbol);
    output->symbol = strdup(symbol);
}

static void output_frame(void *data, struct zdwl_ipc_output_v2 *ipc)
{
    struct bar_output *output = data;
    output->frame(output->selected, output->occupied, output->urgent,
                  output->active,
                  output->symbol, output->title);
}

static const struct zdwl_ipc_output_v2_listener output_listener = {
    .toggle_visibility = output_toggle,
    .active = output_active,
    .tag = output_tag,
    .layout = output_layout,
    .title = output_title,
    .appid = output_appid,
    .layout_symbol = output_symbol,
    .frame = output_frame,
};

struct bar_output *bar_subscribe(GdkMonitor *monitor, Frame frame)
{
    struct bar_output *output = calloc(1, sizeof *output);
    if (!output)
        return NULL;
    output->ipc = zdwl_ipc_manager_v2_get_output(manager, gdk_wayland_monitor_get_wl_output(monitor));
    output->frame = frame;
    zdwl_ipc_output_v2_add_listener(output->ipc, &output_listener, output);
    return output;
}

void bar_unsubscribe(struct bar_output *output)
{
    zdwl_ipc_output_v2_release(output->ipc);
    free(output->title);
    free(output->symbol);
    free(output);
}

void bar_view(struct bar_output *output, uint32_t bit, int toggle)
{
    uint32_t tags = toggle ? output->selected ^ bit : bit;
    if (tags)
        zdwl_ipc_output_v2_set_tags(output->ipc, tags, !toggle);
}

void bar_cycle_layout(struct bar_output *output)
{
    if (layout_count)
        zdwl_ipc_output_v2_set_layout(output->ipc, (output->layout + 1) % layout_count);
}
