"""Apply the local desktop policy to the dwl release selected by Nixpkgs."""

import re
from pathlib import Path


def replace(source, pattern, text):
    result, count = re.subn(pattern, lambda _: text, source, flags=re.M | re.S)
    if count != 1:
        raise SystemExit(f"Expected one dwl match for {pattern!r}, found {count}")
    return result


def function(source, signature, transform):
    pattern = rf"^{re.escape(signature)}\n\{{\n.*?^\}}"
    match = re.search(pattern, source, re.M | re.S)
    if match is None:
        raise SystemExit(f"Missing dwl function {signature}")
    return source[:match.start()] + transform(match[0]) + source[match.end():]


config = Path("config.def.h").read_text()
config = replace(config, r"^#define TAGCOUNT[^\n]*\n", "")
config = replace(config, r"\bborderpx[ \t]*= \d+", "borderpx = 3")
config = replace(config, r"\bbordercolor\[\][ \t]*= COLOR\(0x[0-9a-fA-F]+\)", "bordercolor[] = COLOR(0x595959aa)")
config = replace(config, r"\bfocuscolor\[\][ \t]*= COLOR\(0x[0-9a-fA-F]+\)", "focuscolor[] = COLOR(0x643e4aff)")
config = replace(config, r"static const Rule rules\[\] = \{.*?^\};", "static const Rule rules[] = {{NULL, NULL, 0, 0, -1}};")
config = replace(config, r"static const Layout layouts\[\] = \{.*?static const MonitorRule monrules\[\] = \{.*?^\};", '#include "layouts.h"')
config = replace(config, r"static const struct xkb_rule_names xkb_rules = \{.*?^\};", '''
static const struct xkb_rule_names xkb_rules = {
	.layout = "us,ru",
	.options = "grp:win_space_toggle",
};'''.lstrip())
config = replace(config, r"\bnatural_scrolling = [^;]+", "natural_scrolling = 0")
config = replace(config, r"\baccel_speed = [^;]+", "accel_speed = 0.0")
config = replace(config, r"^#define MODKEY\b.*\Z", '#include "bindings.h"\n')
Path("config.h").write_text(config)

source = Path("dwl.c").read_text()
source = replace(source, r"~WLR_MODIFIER_CAPS", "~(WLR_MODIFIER_CAPS | WLR_MODIFIER_MOD2)")
source = replace(source, r"^#define TAGMASK", "#define TAGCOUNT (9)\n#define TAGMASK")
source = replace(source, r"\tuint32_t tagset\[2\];", """	uint32_t tagset[2];
	unsigned int taglayouts[TAGCOUNT + 1];
	struct OutputState *output_state;""")
source = replace(source, r"\tint isfloating, isurgent, isfullscreen;", """	int isfloating, isurgent, isfullscreen;
	struct OutputState *restore_output;
	struct wlr_box restore_geom;""")
source = replace(source, r'#include "client.h"', '#include "client.h"\n#include "desktop.h"\n#include "ipc.h"')
source = replace(source, r"wlr_xcursor_manager_create\(NULL, 24\)", 'wlr_xcursor_manager_create(getenv("XCURSOR_THEME"), 24)')
source = replace(source, r"\bwl_list_init\(&mons\);", "wl_list_init(&mons);\n\tipc_setup();")
source = replace(source, r"\bm->wlr_output->data = NULL;", "ipc_forget_monitor(m);\n\tm->wlr_output->data = NULL;")

# A tiled client may request more space than its cell. Keep its frame in the
# layout and clip oversized buffers to the content area inside both borders.
source = function(source, "applybounds(Client *c, struct wlr_box *bbox)", lambda body: replace(
    body, r"\t\tclient_get_size_hints\(c, &max, &min\);", """		client_get_size_hints(c, &max, &min);
		if (!c->isfloating)
			min = (struct wlr_box){0};"""
))
source = function(source, "resize(Client *c, struct wlr_box geo, int interact)", lambda body: replace(
    replace(body, r"\tclient_set_bounds\(c, geo.width, geo.height\);\n", ""),
    r"\tclient_set_size\(c, c->geom.width - 2 \* c->bw, c->geom.height - 2 \* c->bw\);\n\tclient_get_clip\(c, &clip\);",
    """	client_get_clip(c, &clip);
	if (!c->isfloating) {
		clip.width = c->geom.width - 2 * c->bw;
		clip.height = c->geom.height - 2 * c->bw;
		client_set_bounds(c, clip.width, clip.height);
	} else {
		client_set_bounds(c, geo.width, geo.height);
	}
	client_set_size(c, c->geom.width - 2 * c->bw, c->geom.height - 2 * c->bw);"""
))
source = function(source, "arrange(Monitor *m)", lambda body: replace(
    body, r"\bstrncpy\(m->ltsymbol,", "m->lt[m->sellt] = &layouts[m->taglayouts[layoutslot(m)]];\n\tstrncpy(m->ltsymbol,"
))
source = function(source, "monocle(Monitor *m)", lambda body: replace(
    body, r"resize\(c, m->w, 0\);", "resize(c, tilearea(m), 0);"
))
source = function(source, "dirtomon(enum wlr_direction dir)", lambda body: replace(
    body, r"\tstruct wlr_output \*next;", """\tstruct wlr_output *next;
	Monitor *m;

	if (dir == MONITOR_NEXT) {
		if (!selmon)
			return NULL;
		wl_list_for_each(m, &selmon->link, link) {
			if (&m->link != &mons && m->wlr_output->enabled)
				return m;
		}
		return selmon;
	}"""
))
source = function(source, "createmon(struct wl_listener *listener, void *data)", lambda body: replace(
    replace(body, r"strstr\(wlr_output->name, r->name\)", "!strcmp(wlr_output->name, r->name)"),
    r"wlr_output_commit_state\(wlr_output, &state\)",
    "configureoutput(wlr_output, &state);\n\twlr_output_commit_state(wlr_output, &state)"
))
source = function(source, "createmon(struct wl_listener *listener, void *data)", lambda body: replace(
    body, r"m->lt\[0\] = r->lt;",
    "m->lt[0] = r->lt;\n"
    "\t\t\tif (r->name)\n"
    "\t\t\t\tm->output_state = &output_states[r - monrules];\n"
    "\t\t\tfor (i = 0; i < LENGTH(m->taglayouts); i++)\n"
    "\t\t\t\tm->taglayouts[i] = r->lt - layouts;"
))
source = function(source, "mapnotify(struct wl_listener *listener, void *data)", lambda body: replace(
    body, r"\tprintstatus\(\);", """	if (p && p->restore_output) {
		/* Dialogs opened during a reconnect follow their parent. */
		c->restore_output = p->restore_output;
		c->restore_geom = (struct wlr_box){0};
		c->tags = p->tags;
	}
	centerfloating(c);
	printstatus();"""
))
source = function(source, "closemon(Monitor *m)", lambda body: replace(
    body, r"\t/\* update selmon.*?(?=\tfocusclient\()", """	Monitor *other;

	if (m == selmon) {
		selmon = NULL;
		wl_list_for_each(other, &mons, link) {
			if (other != m && other->wlr_output->enabled) {
				selmon = other;
				break;
			}
		}
	}
	disconnectoutput(m);
"""
))
source = function(source, "updatemons(struct wl_listener *listener, void *data)", lambda body: replace(
    replace(body, r"wlr_output_layout_add_auto\(output_layout, m->wlr_output\);", "addoutput(m);"),
    r"\t\tarrangelayers\(m\);", "\t\tarrangelayers(m);\n\t\trestoreoutput(m);"
))
source = function(source, "updatemons(struct wl_listener *listener, void *data)", lambda body: replace(
    body, r"if \(!c->mon && client_surface\(c\)->mapped\)",
    """if (!c->mon && client_surface(c)->mapped
					&& !(c->restore_output && c->restore_output->fallback))"""
))
source = function(source, "configurex11(struct wl_listener *listener, void *data)", lambda body: replace(
    body, r"\tif \(\(c->isfloating", "\tif (!c->mon)\n\t\treturn;\n\tif ((c->isfloating"
))
source = function(source, "setmon(Client *c, Monitor *m, uint32_t newtags)", lambda body: replace(
    body, r"\tif \(oldmon == m\)", """	/* Manual moves and unmaps cancel a pending return to a disconnected output. */
	if (!newtags)
		c->restore_output = NULL;
	if (oldmon == m)"""
))
source = function(source, "printstatus(void)", lambda body: replace(
    body, r"\bfflush\(stdout\);", "fflush(stdout);\n\tipc_publish();"
))
source = function(source, "focusclient(Client *c, int lift)", lambda body: replace(
    body, r"\tif \(!client_is_unmanaged\(c\)\)\n\t\tfocused_client = c;", """\tif (!client_is_unmanaged(c)) {
		focused_client = c;
		if (lift)
			schedule_cursor_center();
	}"""
))
source = function(source, "tag(const Arg *arg)", lambda body: replace(
    body, r"\tfocusclient\(focustop\(selmon\), 1\);\n\tarrange\(selmon\);\n\tprintstatus\(\);", """\tif (sel->tags == selmon->tagset[selmon->seltags]) {
		printstatus();
		return;
	}
	view(arg);
	schedule_cursor_center();"""
))
source = function(source, "axisnotify(struct wl_listener *listener, void *data)", lambda body: replace(
    body, r"if \(CLEANMASK\(mods\) == CLEANMASK\(a->mod\)",
    "if (!locked && event->delta != 0 && CLEANMASK(mods) == CLEANMASK(a->mod)"
))
source = function(source, "keypress(struct wl_listener *listener, void *data)", lambda body: replace(
    replace(body, r"xkb_layout_index_t layout = [^;]+;", "xkb_layout_index_t layout = 0;"),
    r"if \(!locked && event->state == WL_KEYBOARD_KEY_STATE_PRESSED\) \{",
    """if (event->state == WL_KEYBOARD_KEY_STATE_PRESSED && event->keycode <= KEY_MAX
			&& specialkey(group->mods, keycode, group->keysyms[0])) {
		consumed[event->keycode] = 1;
		wl_event_source_timer_update(group->key_repeat_source, 0);
		return;
	}
	if (!locked && event->state == WL_KEYBOARD_KEY_STATE_PRESSED) {"""
))
Path("dwl.c").write_text(source)
