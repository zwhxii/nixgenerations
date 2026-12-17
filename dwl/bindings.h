#define SUPER WLR_MODIFIER_LOGO
#define SHIFT WLR_MODIFIER_SHIFT
#define CTRL WLR_MODIFIER_CTRL
#define ALT WLR_MODIFIER_ALT
#define CMD(command) { .v = (const char *const[]){ "/bin/sh", "-c", command, NULL } }
#define TAGKEYS(key, tagindex) \
	{ SUPER, key, view, {.ui = 1u << tagindex} }, \
	{ SUPER | SHIFT, key, tag, {.ui = 1u << tagindex} }, \
	{ SUPER | ALT, key, toggletag, {.ui = 1u << tagindex} }
#define CHVT(n) { CTRL | ALT, XKB_KEY_F##n, chvt, {.ui = n} }
#define ARROWS(mod, action) \
	{ mod, XKB_KEY_Left, action, {.i = WLR_DIRECTION_LEFT} }, \
	{ mod, XKB_KEY_Right, action, {.i = WLR_DIRECTION_RIGHT} }, \
	{ mod, XKB_KEY_Up, action, {.i = WLR_DIRECTION_UP} }, \
	{ mod, XKB_KEY_Down, action, {.i = WLR_DIRECTION_DOWN} }

enum { MONITOR_NEXT = 0 };

static const Key keys[] = {
	{ SUPER, XKB_KEY_w, focusmon, {.i = MONITOR_NEXT} },
	{ SUPER | SHIFT, XKB_KEY_w, tagmon, {.i = MONITOR_NEXT} },
	{ SUPER | CTRL, XKB_KEY_Right, focusstack, {.i = 1} },
	{ SUPER | CTRL, XKB_KEY_Left, focusstack, {.i = -1} },
	{ SUPER, XKB_KEY_q, spawn, CMD("kitty") },
	{ SUPER, XKB_KEY_r, spawn, CMD("wmenu-run") },
	{ SUPER, XKB_KEY_c, killclient, {0} },
	{ SUPER, XKB_KEY_m, quit, {0} },
	{ SUPER, XKB_KEY_v, togglefloating, {0} },
	ARROWS(SUPER, focusdirection),
	ARROWS(SUPER | SHIFT, exchangedirection),
	TAGKEYS(XKB_KEY_1, 0),
	TAGKEYS(XKB_KEY_2, 1),
	TAGKEYS(XKB_KEY_3, 2),
	TAGKEYS(XKB_KEY_4, 3),
	TAGKEYS(XKB_KEY_5, 4),
	TAGKEYS(XKB_KEY_6, 5),
	TAGKEYS(XKB_KEY_7, 6),
	TAGKEYS(XKB_KEY_8, 7),
	TAGKEYS(XKB_KEY_9, 8),
	{ 0, XKB_KEY_XF86AudioRaiseVolume, spawn, CMD("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+") },
	{ 0, XKB_KEY_XF86AudioLowerVolume, spawn, CMD("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-") },
	{ 0, XKB_KEY_XF86AudioMute, spawn, CMD("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle") },
	{ 0, XKB_KEY_XF86AudioMicMute, spawn, CMD("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle") },
	{ 0, XKB_KEY_XF86MonBrightnessUp, spawn, CMD("brightnessctl -e4 -n2 set 5%+") },
	{ 0, XKB_KEY_XF86MonBrightnessDown, spawn, CMD("brightnessctl -e4 -n2 set 5%-") },
	{ SUPER, XKB_KEY_Tab, spawn, CMD("@screenshot@") },
	{ 0, XKB_KEY_Print, spawn, CMD("grim") },
	{ 0, XKB_KEY_XF86Tools, spawn, CMD("kitty -e codex") },
	CHVT(1), CHVT(2), CHVT(3), CHVT(4), CHVT(5), CHVT(6),
	CHVT(7), CHVT(8), CHVT(9), CHVT(10), CHVT(11), CHVT(12),
};

static const Key media_keys[] = {
	{ 0, XKB_KEY_XF86AudioNext, spawn, CMD("playerctl next") },
	{ 0, XKB_KEY_XF86AudioPlay, spawn, CMD("playerctl play-pause") },
	{ 0, XKB_KEY_XF86AudioPrev, spawn, CMD("playerctl previous") },
};

static const Button buttons[] = {
	{ SUPER, BTN_LEFT, moveresize, {.ui = CurMove} },
	{ SUPER, BTN_RIGHT, moveresize, {.ui = CurResize} },
};

static const Axis axes[] = {
	{ SUPER | CTRL, AxisUp, focusstack, {.i = 1} },
	{ SUPER | CTRL, AxisDown, focusstack, {.i = 1} },
};
