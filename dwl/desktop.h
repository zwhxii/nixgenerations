/* Policy shared by key bindings, layouts and the Wayland IPC implementation. */
static struct wl_event_source *cursor_center_idle;

static void
center_focused_cursor(void *data)
{
	Client *c = focused_client;
	cursor_center_idle = NULL;
	if (locked || cursor_mode != CurNormal || seat->drag || active_constraint
			|| !c || !c->mon || !VISIBLEON(c, c->mon)
			|| seat->keyboard_state.focused_surface != client_surface(c))
		return;

	wlr_cursor_warp_closest(cursor, NULL,
			c->geom.x + c->geom.width / 2.0,
			c->geom.y + c->geom.height / 2.0);
	motionnotify(0, NULL, 0, 0, 0, 0);
}

static void
schedule_cursor_center(void)
{
	/* Use the window geometry after the caller has arranged the layout. */
	if (!cursor_center_idle && cursor_mode == CurNormal)
		cursor_center_idle = wl_event_loop_add_idle(event_loop, center_focused_cursor, NULL);
}

static unsigned int
layoutslot(Monitor *m)
{
	uint32_t tags = m->tagset[m->seltags];
	/* Keep a separate layout for a view with several selected tags. */
	return tags && !(tags & (tags - 1)) ? (unsigned int)__builtin_ctz(tags) : TAGCOUNT;
}

static void
selectlayout(Monitor *m, unsigned int index)
{
	m->taglayouts[layoutslot(m)] = index;
	arrange(m);
	printstatus();
}

static struct wlr_box
tilearea(Monitor *m)
{
	return m->w;
/*	struct wlr_box area = m->w;
	int xgap = MIN(5, MAX(0, (area.width - 1) / 2));
	int ygap = MIN(5, MAX(0, (area.height - 1) / 2));

	area.x += xgap;
	area.y += ygap;
	area.width -= 2 * xgap;
	area.height -= 2 * ygap;
	return area;
*/	
}

static int
istiled(Client *c, Monitor *m)
{
	return VISIBLEON(c, m) && !c->isfloating && !c->isfullscreen;
}

static void
masterstack(Monitor *m, int master_on_right)
{
	Client *c;
	unsigned int n = 0, i = 0;
	struct wlr_box master = tilearea(m), stack = master;
	int split;

	wl_list_for_each(c, &clients, link)
		n += istiled(c, m);
	if (!n)
		return;

	split = n > 1 ? (int)(master.width * m->mfact) : master.width;
	stack.width -= split;
	master.width = split;
	if (master_on_right)
		master.x += stack.width;
	else
		stack.x += split;

	wl_list_for_each(c, &clients, link) {
		if (!istiled(c, m))
			continue;
		if (!i++) {
			resize(c, master, 0);
		} else {
			struct wlr_box box = stack;
			box.height = stack.height / (n - i + 1);
			resize(c, box, 0);
			stack.y += box.height;
			stack.height -= box.height;
		}
	}
}

static void
tilewithgaps(Monitor *m)
{
	masterstack(m, 0);
}

static void
righttile(Monitor *m)
{
	masterstack(m, 1);
}

static void
dwindle(Monitor *m)
{
	Client *c;
	unsigned int n = 0, i = 0;
	struct wlr_box remaining = tilearea(m);

	wl_list_for_each(c, &clients, link)
		n += istiled(c, m);

	wl_list_for_each(c, &clients, link) {
		struct wlr_box box = remaining;
		if (!istiled(c, m))
			continue;
		if (++i < n && box.width > 1 && box.height > 1) {
			if (box.width >= box.height) {
				box.width /= 2;
				box.width = MAX(1, box.width);
				remaining.x += box.width;
				remaining.width -= box.width;
			} else {
				box.height = MAX(1, box.height / 2);
				remaining.y += box.height;
				remaining.height -= box.height;
			}
		}
		resize(c, box, 0);
	}
}

static Client *
directionclient(Client *from, int direction)
{
	Client *c, *best = NULL;
	double best_score = HUGE_VAL;
	int horizontal = direction == WLR_DIRECTION_LEFT || direction == WLR_DIRECTION_RIGHT;
	int sign = direction == WLR_DIRECTION_RIGHT || direction == WLR_DIRECTION_DOWN ? 1 : -1;

	wl_list_for_each(c, &clients, link) {
		struct wlr_box a = from->geom, b = c->geom;
		double dx = (b.x + b.width / 2.0) - (a.x + a.width / 2.0);
		double dy = (b.y + b.height / 2.0) - (a.y + a.height / 2.0);
		double forward = sign * (horizontal ? dx : dy);
		double side = fabs(horizontal ? dy : dx);
		double score = forward + 2 * side;

		if (c != from && VISIBLEON(c, from->mon) && forward > 0 && score < best_score) {
			best = c;
			best_score = score;
		}
	}
	return best;
}

static void
focusdirection(const Arg *arg)
{
	Client *from = selmon ? focustop(selmon) : NULL;
	Client *to = from ? directionclient(from, arg->i) : NULL;
	if (to)
		focusclient(to, 1);
}

static void
exchangedirection(const Arg *arg)
{
	Client *from = selmon ? focustop(selmon) : NULL;
	Client *to = from ? directionclient(from, arg->i) : NULL;
	struct wl_list placeholder;
	struct wlr_box original;

	if (!to || from->isfullscreen || to->isfullscreen)
		return;
	if (from->isfloating && to->isfloating) {
		original = from->geom;
		resize(from, to->geom, 0);
		resize(to, original, 0);
	} else if (!from->isfloating && !to->isfloating) {
		wl_list_insert(&from->link, &placeholder);
		wl_list_remove(&from->link);
		wl_list_insert(&to->link, &from->link);
		wl_list_remove(&to->link);
		wl_list_insert(&placeholder, &to->link);
		wl_list_remove(&placeholder);
		arrange(selmon);
	}
}

static void
configureoutput(struct wlr_output *output, struct wlr_output_state *state)
{
	struct wlr_output_mode *mode, *best = NULL;
	int width, height, refresh, vrr;

	if (!strcmp(output->name, "DP-1")) {
		width = 2560;
		height = 1440;
		refresh = 240000;
		vrr = 1;
	} else if (!strcmp(output->name, "HDMI-A-1")) {
		width = 1920;
		height = 1080;
		refresh = 75000;
		vrr = 0;
	} else {
		return;
	}
	wl_list_for_each(mode, &output->modes, link) {
		if (mode->width == width && mode->height == height &&
		    (!best || abs(mode->refresh - refresh) < abs(best->refresh - refresh)))
			best = mode;
	}
	if (best && abs(best->refresh - refresh) <= 1000)
		wlr_output_state_set_mode(state, best);
	if (vrr || output->adaptive_sync_status == WLR_OUTPUT_ADAPTIVE_SYNC_ENABLED) {
		wlr_output_state_set_adaptive_sync_enabled(state, vrr);
		if (vrr && !wlr_output_test_state(output, state))
			wlr_output_state_set_adaptive_sync_enabled(state, 0);
	}
}

static int
specialkey(uint32_t mods, uint32_t keycode, xkb_keysym_t sym)
{
	const Key *key;
	mods = CLEANMASK(mods);

	if (!locked && selmon && mods == SUPER) {
		switch (keycode) {
		case 90: selectlayout(selmon, Dwindle); return 1;
		case 87: selectlayout(selmon, Tile); return 1;
		case 88: selectlayout(selmon, RightTile); return 1;
		case 89: selectlayout(selmon, Monocle); return 1;
		}
	}
	for (key = media_keys; key < END(media_keys); key++) {
		if (mods == key->mod && sym == key->keysym) {
			key->func(&key->arg);
			return 1;
		}
	}
	return 0;
}
