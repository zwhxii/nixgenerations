import os

import gi

gi.require_version("DbusmenuGtk3", "0.4")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import DbusmenuGtk3, Gdk, GdkPixbuf, Gio, GLib, Gtk


WATCHER = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
PROPERTIES = "org.freedesktop.DBus.Properties"
WATCHER_XML = f"""
<node>
  <interface name="{WATCHER}">
    <method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
    <method name="RegisterStatusNotifierHost"><arg type="s" direction="in"/></method>
    <property name="RegisteredStatusNotifierItems" type="as" access="read"/>
    <property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
    <property name="ProtocolVersion" type="i" access="read"/>
    <signal name="StatusNotifierItemRegistered"><arg type="s"/></signal>
    <signal name="StatusNotifierItemUnregistered"><arg type="s"/></signal>
    <signal name="StatusNotifierHostRegistered"/>
  </interface>
</node>
"""
ICON_SIZE = 16


class TrayItem:
    def __init__(self, tray, address):
        self.tray = tray
        self.service, _, path = address.partition("/")
        self.path = f"/{path}" if path else "/StatusNotifierItem"
        self.props = None
        self.views = {}
        self.pending = Gio.Cancellable()
        self.signals = [
            tray.bus.signal_subscribe(self.service, iface, None, self.path, None,
                                      Gio.DBusSignalFlags.NONE, self.changed)
            for iface in (ITEM, PROPERTIES)
        ]
        self.refresh()

    def changed(self, *args):
        self.refresh()

    def refresh(self):
        self.tray.bus.call(self.service, self.path, PROPERTIES, "GetAll",
                           GLib.Variant("(s)", (ITEM,)), None, Gio.DBusCallFlags.NONE,
                           3000, self.pending, self.loaded)

    def loaded(self, bus, result):
        try:
            props, = bus.call_finish(result).unpack()
        except GLib.Error:
            return
        if self.pending.is_cancelled():
            return
        self.props = props
        for view in self.views.values():
            view.update()

    def add_view(self, box):
        view = TrayItemView(self, box)
        self.views[box] = view
        if self.props is not None:
            view.update()

    def remove_view(self, box):
        self.views.pop(box).destroy()

    def activate(self, method, event):
        self.tray.bus.call(self.service, self.path, ITEM, method,
                           GLib.Variant("(ii)", (int(event.x_root), int(event.y_root))),
                           None, Gio.DBusCallFlags.NONE, 3000, None, None)

    def destroy(self):
        self.pending.cancel()
        for subscription in self.signals:
            self.tray.bus.signal_unsubscribe(subscription)
        for box in list(self.views):
            self.remove_view(box)


class TrayItemView:
    def __init__(self, item, box):
        self.item = item
        self.box = box
        self.button = Gtk.EventBox(no_show_all=True)
        self.image = Gtk.Image()
        self.image.set_pixel_size(ICON_SIZE)
        self.button.add(self.image)
        self.button.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.image.show()
        self.button.connect("button-press-event", self.click)
        box.pack_start(self.button, False, False, 0)
        self.menu = None
        self.menu_path = None

    def update(self):
        props = self.item.props
        status = props.get("Status")
        attention_icon = status == "NeedsAttention" and self.set_icon("AttentionIcon")
        if not attention_icon and not self.set_icon("Icon"):
            self.image.set_from_icon_name("application-x-executable", Gtk.IconSize.MENU)

        tooltip = props.get("ToolTip")
        self.button.set_tooltip_text(tooltip[2] if tooltip and tooltip[2] else props.get("Title"))
        menu_path = props.get("Menu")
        if menu_path != self.menu_path:
            if self.menu:
                self.menu.destroy()
            self.menu_path = menu_path
            self.menu = (
                DbusmenuGtk3.Menu.new(self.item.service, menu_path)
                if menu_path and menu_path not in ("/", "/NO_DBUSMENU") else None
            )
        self.button.show()
        self.box.show()

    def set_icon(self, prefix):
        props = self.item.props
        name = props.get(prefix + "Name")
        if name:
            theme = Gtk.IconTheme.get_default()
            directory = props.get("IconThemePath")
            if directory:
                theme = Gtk.IconTheme.new()
                theme.set_screen(Gdk.Screen.get_default())
                theme.prepend_search_path(directory)
            try:
                if os.path.isabs(name):
                    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(name, ICON_SIZE, ICON_SIZE, True)
                    self.image.set_from_pixbuf(pixbuf)
                    return True
                icon = theme.lookup_icon(name, ICON_SIZE, Gtk.IconLookupFlags.FORCE_SIZE)
                if icon:
                    self.image.set_from_pixbuf(icon.load_icon())
                    return True
            except GLib.Error:
                pass

        images = [
            (w, h, data) for w, h, data in props.get(prefix + "Pixmap", [])
            if w > 0 and h > 0 and len(data) == 4 * w * h
        ]
        if not images:
            return False
        w, h, data = min(images, key=lambda item: abs(max(item[:2]) - ICON_SIZE))
        argb = bytes(data)
        rgba = bytearray(argb)
        rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4] = (
            argb[1::4], argb[2::4], argb[3::4], argb[0::4]
        )
        pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(bytes(rgba)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, 4 * w
        )
        self.image.set_from_pixbuf(pixbuf.scale_simple(
            ICON_SIZE, ICON_SIZE, GdkPixbuf.InterpType.BILINEAR
        ))
        return True

    def click(self, button, event):
        use_menu = event.button == 3 or (event.button == 1 and self.item.props.get("ItemIsMenu"))
        if use_menu and self.menu:
            self.menu.popup_at_widget(button, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, event)
            return True
        method = "ContextMenu" if use_menu else {1: "Activate", 2: "SecondaryActivate"}.get(event.button)
        if not method:
            return False
        self.item.activate(method, event)
        return True

    def destroy(self):
        if self.menu:
            self.menu.destroy()
        self.button.destroy()
        if not any(child.get_visible() for child in self.box.get_children()):
            self.box.hide()


class Tray:
    def __init__(self):
        self.views = []
        self.items = {}
        self.registered = {}
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.watcher_iface = Gio.DBusNodeInfo.new_for_xml(WATCHER_XML).interfaces[0]
        self.export = self.bus.register_object(WATCHER_PATH, self.watcher_iface,
                                               self.register, self.get_property, None)
        self.host_name = f"org.kde.StatusNotifierHost-{os.getpid()}"
        self.host = Gio.bus_own_name_on_connection(
            self.bus, self.host_name, Gio.BusNameOwnerFlags.NONE, None, None
        )
        self.watcher = Gio.bus_own_name_on_connection(
            self.bus, WATCHER, Gio.BusNameOwnerFlags.NONE, None, None
        )
        self.owner_changes = self.bus.signal_subscribe(
            "org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged",
            "/org/freedesktop/DBus", None, Gio.DBusSignalFlags.NONE, self.owner_changed
        )
        self.watcher_signals = self.bus.signal_subscribe(
            WATCHER, WATCHER, None, WATCHER_PATH, None, Gio.DBusSignalFlags.NONE, self.watcher_signal
        )
        self.watch = Gio.bus_watch_name_on_connection(
            self.bus, WATCHER, Gio.BusNameWatcherFlags.NONE, self.watcher_appeared, self.watcher_gone
        )

    def create_view(self):
        box = Gtk.Box(spacing=12, no_show_all=True)
        self.views.append(box)
        for item in self.items.values():
            item.add_view(box)
        return box

    def remove_view(self, box):
        self.views.remove(box)
        for item in self.items.values():
            item.remove_view(box)

    def register(self, bus, sender, path, iface, method, params, invocation):
        address, = params.unpack()
        if method == "RegisterStatusNotifierHost":
            self.bus.emit_signal(None, WATCHER_PATH, WATCHER, "StatusNotifierHostRegistered", None)
        elif address.startswith("/") or Gio.dbus_is_name(address):
            service = sender if address.startswith("/") else address
            item = sender + address if address.startswith("/") else address + "/StatusNotifierItem"
            if item not in self.registered:
                self.registered[item] = service
                self.emit_registration("StatusNotifierItemRegistered", item)
        else:
            invocation.return_dbus_error("org.freedesktop.DBus.Error.InvalidArgs", "Invalid service name")
            return
        invocation.return_value(None)

    def get_property(self, bus, sender, path, iface, name):
        if name == "RegisteredStatusNotifierItems":
            return GLib.Variant("as", list(self.registered))
        if name == "ProtocolVersion":
            return GLib.Variant("i", 0)
        return GLib.Variant("b", True)

    def owner_changed(self, bus, sender, path, iface, signal, params):
        name, old, new = params.unpack()
        if not old or old == new:
            return
        for item, service in list(self.registered.items()):
            if service == name:
                del self.registered[item]
                self.emit_registration("StatusNotifierItemUnregistered", item)

    def emit_registration(self, signal, item):
        self.bus.emit_signal(None, WATCHER_PATH, WATCHER, signal, GLib.Variant("(s)", (item,)))
        self.bus.emit_signal(
            None, WATCHER_PATH, PROPERTIES, "PropertiesChanged",
            GLib.Variant("(sa{sv}as)", (
                WATCHER, {"RegisteredStatusNotifierItems": GLib.Variant("as", list(self.registered))}, [],
            )),
        )

    def watcher_appeared(self, bus, name, owner):
        self.pending = Gio.Cancellable()
        bus.call(owner, WATCHER_PATH, WATCHER, "RegisterStatusNotifierHost",
                 GLib.Variant("(s)", (self.host_name,)), None, Gio.DBusCallFlags.NONE,
                 3000, self.pending, None)
        bus.call(owner, WATCHER_PATH, PROPERTIES, "Get",
                 GLib.Variant("(ss)", (WATCHER, "RegisteredStatusNotifierItems")), None,
                 Gio.DBusCallFlags.NONE, 3000, self.pending, self.list_loaded)

    def watcher_gone(self, *args):
        if hasattr(self, "pending"):
            self.pending.cancel()
        for address in list(self.items):
            self.remove(address)

    def list_loaded(self, bus, result):
        try:
            addresses, = bus.call_finish(result).unpack()
        except GLib.Error:
            return
        for address in addresses:
            self.add(address)

    def watcher_signal(self, bus, sender, path, iface, signal, params):
        if signal == "StatusNotifierItemRegistered":
            self.add(params.unpack()[0])
        elif signal == "StatusNotifierItemUnregistered":
            self.remove(params.unpack()[0])

    def add(self, address):
        service, _, path = address.partition("/")
        if address not in self.items and Gio.dbus_is_name(service) and (
            not path or GLib.Variant.is_object_path("/" + path)
        ):
            item = TrayItem(self, address)
            self.items[address] = item
            for box in self.views:
                item.add_view(box)

    def remove(self, address):
        item = self.items.pop(address, None)
        if item:
            item.destroy()

    def close(self):
        self.watcher_gone()
        Gio.bus_unwatch_name(self.watch)
        Gio.bus_unown_name(self.watcher)
        Gio.bus_unown_name(self.host)
        self.bus.unregister_object(self.export)
        self.bus.signal_unsubscribe(self.owner_changes)
        self.bus.signal_unsubscribe(self.watcher_signals)
