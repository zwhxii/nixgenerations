enum { Dwindle, Tile, RightTile, Monocle };

static void dwindle(Monitor *m);
static void tilewithgaps(Monitor *m);
static void righttile(Monitor *m);
static void focusdirection(const Arg *arg);
static void exchangedirection(const Arg *arg);

static const Layout layouts[] = {
	[Dwindle] = { "dwindle", dwindle },
	[Tile] = { "tile", tilewithgaps },
	[RightTile] = { "right_tile", righttile },
	[Monocle] = { "monocle", monocle },
};

static const MonitorRule monrules[] = {
	{ "DP-1", 0.55f, 1, 1, &layouts[RightTile], WL_OUTPUT_TRANSFORM_NORMAL, 0, 0 },
	{ "HDMI-A-1", 0.55f, 1, 1, &layouts[Tile], WL_OUTPUT_TRANSFORM_NORMAL, 2560, 250 },
	{ NULL, 0.55f, 1, 1, &layouts[Tile], WL_OUTPUT_TRANSFORM_NORMAL, -1, -1 },
};
