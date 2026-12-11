import ctypes
from datetime import datetime
from pathlib import Path
import signal

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, GLibUnix, Gtk, GtkLayerShell, Pango

from tray import Tray


ROOT = Path(__file__).resolve().parent
FRAME = ctypes.CFUNCTYPE(None, *([ctypes.c_uint32] * 4), ctypes.c_char_p, ctypes.c_char_p)
ipc = ctypes.CDLL(str(ROOT / "ipc.so"))
ipc.bar_init.argtypes = [ctypes.c_void_p]
ipc.bar_init.restype = ctypes.c_uint32
ipc.bar_subscribe.argtypes = [ctypes.c_void_p, FRAME]
ipc.bar_subscribe.restype = ctypes.c_void_p
ipc.bar_unsubscribe.argtypes = [ctypes.c_void_p]
ipc.bar_unsubscribe.restype = None
ipc.bar_view.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int]
ipc.bar_view.restype = None
ipc.bar_cycle_layout.argtypes = [ctypes.c_void_p]
ipc.bar_cycle_layout.restype = None

gpointer = ctypes.pythonapi.PyCapsule_GetPointer
gpointer.argtypes = [ctypes.py_object, ctypes.c_char_p]
gpointer.restype = ctypes.c_void_p


def label(text="", name=None):
    widget = Gtk.Label(label=text, xalign=0)
    if name:
        widget.set_name(name)
    return widget


def memory():
    values = {}
    with open("/proc/meminfo", encoding="ascii") as source:
        for line in source:
            key, value = line.split(":", 1)
            if key in ("MemTotal", "MemAvailable"):
                values[key] = int(value.split()[0])
    total = values["MemTotal"]
    used = total - values["MemAvailable"]
    return f"RAM {used / 2**20:.1f}/{total / 2**20:.1f} GiB"


class Bar:
    def __init__(self, panel, monitor):
        self.window = Gtk.Window(title="dwlbar", decorated=False)
        self.window.set_name("dwlbar")
        GtkLayerShell.init_for_window(self.window)
        GtkLayerShell.set_namespace(self.window, "dwlbar")
        GtkLayerShell.set_monitor(self.window, monitor)
        GtkLayerShell.set_layer(self.window, GtkLayerShell.Layer.TOP)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self.window, edge, True)
        GtkLayerShell.auto_exclusive_zone_enable(self.window)

        row = Gtk.Box()
        row.set_size_request(-1, 24)
        self.tags = []
        for index in range(panel.tag_count):
            tag = Gtk.EventBox()
            tag.set_name("tag")
            tag.add(Gtk.Label(label=str(index + 1), margin_start=10, margin_end=10))
            tag.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            tag.connect("button-press-event", self.click_tag, 1 << index)
            row.pack_start(tag, False, False, 0)
            self.tags.append(tag)

        self.layout = label(name="layout")
        layout_button = Gtk.EventBox()
        layout_button.add(self.layout)
        layout_button.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        layout_button.connect("button-press-event", self.click_layout)
        row.pack_start(layout_button, False, False, 0)

        self.title = label(name="title")
        self.title.set_ellipsize(Pango.EllipsizeMode.END)
        self.title.set_width_chars(1)
        row.pack_start(self.title, True, True, 0)

        self.window.add(row)
        self.frame = FRAME(self.update)
        self.subscription = ipc.bar_subscribe(gpointer(monitor.__gpointer__, None), self.frame)
        if not self.subscription:
            raise RuntimeError("Could not subscribe to dwl output")

        status = Gtk.Box(spacing=24, margin_start=7, margin_end=7)
        self.memory_label = label()
        self.clock = label()
        self.tray_view = panel.tray.create_view()
        for widget in (self.memory_label, self.clock, self.tray_view):
            status.pack_start(widget, False, False, 0)
        row.pack_start(status, False, False, 0)
        self.window.show_all()

    def click_tag(self, widget, event, bit):
        if event.button in (1, 3):
            ipc.bar_view(self.subscription, bit, event.button == 3)
            return True
        return False

    def click_layout(self, widget, event):
        if event.button == 1:
            ipc.bar_cycle_layout(self.subscription)
            return True
        return False

    def update(self, selected, occupied, urgent, _active, symbol, title):
        for index, tag in enumerate(self.tags):
            context = tag.get_style_context()
            for name, mask in (("selected", selected), ("occupied", occupied), ("urgent", urgent)):
                if mask & (1 << index):
                    context.add_class(name)
                else:
                    context.remove_class(name)
        self.layout.set_text((symbol or b"").decode(errors="replace"))
        self.title.set_text((title or b"").decode(errors="replace"))

    def set_status(self, memory_text, clock_text):
        self.memory_label.set_text(memory_text)
        self.clock.set_text(clock_text)

    def destroy(self):
        ipc.bar_unsubscribe(self.subscription)
        self.window.destroy()


class Panel:
    def __init__(self, display):
        self.tag_count = ipc.bar_init(gpointer(display.__gpointer__, None))
        if not 0 < self.tag_count <= 32:
            raise SystemExit("dwlbar: dwl IPC v2 is unavailable")
        self.bars = {}
        self.tray = Tray()
        self.update_status()
        display.connect("monitor-added", self.add_monitor)
        display.connect("monitor-removed", self.remove_monitor)
        for index in range(display.get_n_monitors()):
            self.add_monitor(display, display.get_monitor(index))
        GLib.timeout_add_seconds(2, self.update_status)

    def add_monitor(self, display, monitor):
        bar = Bar(self, monitor)
        self.bars[monitor] = bar
        bar.set_status(*self.status)

    def remove_monitor(self, display, monitor):
        bar = self.bars.pop(monitor)
        self.tray.remove_view(bar.tray_view)
        bar.destroy()

    def update_status(self):
        self.status = (memory(), f"{datetime.now():%H:%M}")
        for bar in self.bars.values():
            bar.set_status(*self.status)
        return GLib.SOURCE_CONTINUE


def main():
    display = Gdk.Display.get_default()
    if display is None or not GtkLayerShell.is_supported():
        raise SystemExit("dwlbar: a Wayland session with layer-shell is required")
    css = Gtk.CssProvider()
    css.load_from_path(str(ROOT / "style.css"))
    Gtk.StyleContext.add_provider_for_screen(
        display.get_default_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    panel = Panel(display)
    for sig in (signal.SIGTERM, signal.SIGINT):
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, sig, Gtk.main_quit)
    Gtk.main()
    panel.tray.close()


if __name__ == "__main__":
    main()
