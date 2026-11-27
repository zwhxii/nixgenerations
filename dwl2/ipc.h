#include "dwl-ipc-server.h"

typedef struct {
	struct wl_list link;
	struct wl_resource *resource;
	Monitor *monitor;
} IpcOutput;

static struct wl_list ipc_outputs;

static void
ipc_send_status(IpcOutput *subscription)
{
	struct wl_resource *resource = subscription->resource;
	Monitor *m = subscription->monitor;
	Client *c, *focused = focustop(m);
	const char *title = focused ? client_get_title(focused) : NULL;
	const char *appid = focused ? client_get_appid(focused) : NULL;

	zdwl_ipc_output_v2_send_active(resource, m == selmon);
	for (unsigned int i = 0; i < TAGCOUNT; i++) {
		uint32_t tagbit = 1u << i, state = 0, count = 0;
		if (m->tagset[m->seltags] & tagbit)
			state |= ZDWL_IPC_OUTPUT_V2_TAG_STATE_ACTIVE;
		wl_list_for_each(c, &clients, link) {
			if (c->mon != m || !(c->tags & tagbit))
				continue;
			count++;
			if (c->isurgent)
				state |= ZDWL_IPC_OUTPUT_V2_TAG_STATE_URGENT;
		}
		zdwl_ipc_output_v2_send_tag(resource, i, state, count,
				focused && (focused->tags & tagbit));
	}
	zdwl_ipc_output_v2_send_layout(resource, m->taglayouts[layoutslot(m)]);
	zdwl_ipc_output_v2_send_title(resource, title ? title : "");
	zdwl_ipc_output_v2_send_appid(resource, appid ? appid : "");
	zdwl_ipc_output_v2_send_layout_symbol(resource, m->ltsymbol);
	zdwl_ipc_output_v2_send_frame(resource);
}

static void
ipc_publish(void)
{
	IpcOutput *subscription;
	wl_list_for_each(subscription, &ipc_outputs, link)
		if (subscription->monitor)
			ipc_send_status(subscription);
}

static void
ipc_forget_monitor(Monitor *m)
{
	IpcOutput *subscription;
	wl_list_for_each(subscription, &ipc_outputs, link)
		if (subscription->monitor == m)
			subscription->monitor = NULL;
}

static void
ipc_release(struct wl_client *client, struct wl_resource *resource)
{
	wl_resource_destroy(resource);
}

static void
ipc_destroy_subscription(struct wl_resource *resource)
{
	IpcOutput *subscription = wl_resource_get_user_data(resource);
	wl_list_remove(&subscription->link);
	free(subscription);
}

static void
ipc_apply_tags(Monitor *m)
{
	if (m == selmon)
		focusclient(focustop(m), 1);
	arrange(m);
	printstatus();
}

static void
ipc_set_tags(struct wl_client *client, struct wl_resource *resource,
		uint32_t tags, uint32_t toggle_tagset)
{
	IpcOutput *subscription = wl_resource_get_user_data(resource);
	Monitor *m = subscription->monitor;
	tags &= TAGMASK;
	if (locked || !m || !m->wlr_output->enabled || !tags || tags == m->tagset[m->seltags])
		return;
	if (toggle_tagset)
		m->seltags ^= 1;
	m->tagset[m->seltags] = tags;
	ipc_apply_tags(m);
}

static void
ipc_set_client_tags(struct wl_client *client, struct wl_resource *resource,
		uint32_t and_tags, uint32_t xor_tags)
{
	IpcOutput *subscription = wl_resource_get_user_data(resource);
	Monitor *m = subscription->monitor;
	Client *c;
	uint32_t tags;

	if (locked || !m || !m->wlr_output->enabled || !(c = focustop(m)))
		return;
	tags = ((c->tags & and_tags) ^ xor_tags) & TAGMASK;
	if (tags && tags != c->tags) {
		c->tags = tags;
		ipc_apply_tags(m);
	}
}

static void
ipc_set_layout(struct wl_client *client, struct wl_resource *resource, uint32_t index)
{
	IpcOutput *subscription = wl_resource_get_user_data(resource);
	Monitor *m = subscription->monitor;
	if (!locked && m && m->wlr_output->enabled && index < LENGTH(layouts))
		selectlayout(m, index);
}

static const struct zdwl_ipc_output_v2_interface ipc_output_requests = {
	.release = ipc_release,
	.set_tags = ipc_set_tags,
	.set_client_tags = ipc_set_client_tags,
	.set_layout = ipc_set_layout,
};

static void
ipc_get_output(struct wl_client *client, struct wl_resource *manager,
		uint32_t id, struct wl_resource *output_resource)
{
	struct wlr_output *output = wlr_output_from_resource(output_resource);
	struct wl_resource *resource = wl_resource_create(client, &zdwl_ipc_output_v2_interface, 1, id);
	IpcOutput *subscription;

	if (!resource) {
		wl_client_post_no_memory(client);
		return;
	}
	subscription = ecalloc(1, sizeof(*subscription));
	subscription->monitor = output ? output->data : NULL;
	subscription->resource = resource;
	wl_list_insert(&ipc_outputs, &subscription->link);
	wl_resource_set_implementation(resource, &ipc_output_requests,
			subscription, ipc_destroy_subscription);
	if (subscription->monitor)
		ipc_send_status(subscription);
}

static const struct zdwl_ipc_manager_v2_interface ipc_manager_requests = {
	.release = ipc_release,
	.get_output = ipc_get_output,
};

static void
ipc_bind(struct wl_client *client, void *data, uint32_t version, uint32_t id)
{
	struct wl_resource *resource = wl_resource_create(client, &zdwl_ipc_manager_v2_interface, 1, id);

	if (!resource) {
		wl_client_post_no_memory(client);
		return;
	}
	wl_resource_set_implementation(resource, &ipc_manager_requests, NULL, NULL);
	zdwl_ipc_manager_v2_send_tags(resource, TAGCOUNT);
	for (unsigned int i = 0; i < LENGTH(layouts); i++)
		zdwl_ipc_manager_v2_send_layout(resource, layouts[i].symbol);
}

static void
ipc_setup(void)
{
	wl_list_init(&ipc_outputs);
	if (!wl_global_create(dpy, &zdwl_ipc_manager_v2_interface, 1, NULL, ipc_bind))
		die("couldn't create dwl IPC global");
}
