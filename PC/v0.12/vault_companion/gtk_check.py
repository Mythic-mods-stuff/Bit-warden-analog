import argparse
import sys


def diagnose():
    try:
        import gi
    except (ImportError, OSError) as exc:
        return (
            'GTK 4 Python bindings are unavailable: ' + str(exc) + '\n'
            'On Arch Linux install them with:\n'
            '  sudo pacman -S --needed gtk4 python-gobject'
        )

    require_version = getattr(gi, 'require_version', None)
    if not callable(require_version):
        paths = ', '.join(str(path) for path in getattr(gi, '__path__', ())) or 'unknown'
        return (
            'Python found a gi namespace at ' + paths + ', but PyGObject is missing.\n'
            'On Arch Linux install the GTK 4 bindings with:\n'
            '  sudo pacman -S --needed gtk4 python-gobject\n'
            'Then close and reopen the companion.'
        )

    try:
        require_version('Gtk', '4.0')
        require_version('Gdk', '4.0')
        from gi.repository import Gdk, Gtk
        if Gtk.get_major_version() != 4:
            return 'The installed GTK Python bindings are not GTK 4.'
        _ = Gdk.Display
    except (ImportError, OSError, ValueError, AttributeError) as exc:
        return (
            'GTK 4 or its introspection data could not be loaded: ' + str(exc) + '\n'
            'On Arch Linux install the GTK 4 bindings with:\n'
            '  sudo pacman -S --needed gtk4 python-gobject'
        )
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--quiet', action='store_true')
    args = parser.parse_args()
    message = diagnose()
    if message:
        if not args.quiet:
            print(message, file=sys.stderr)
        return 1
    if not args.quiet:
        print('GTK 4 and PyGObject are available.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
