import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description='Pico Vault Companion v0.10: encrypted backup/restore, typing profiles and guided firmware updates')
    parser.add_argument('--demo', action='store_true', help='preview without opening a serial port')
    args = parser.parse_args()
    try:
        from vault_companion.ui import CompanionApplication
    except (ImportError, ValueError):
        print('GTK 4 is unavailable. On Arch install gtk4 and python-gobject, then use ./run.sh.', file=sys.stderr)
        return 1
    return CompanionApplication(args.demo).run([])


if __name__ == '__main__':
    raise SystemExit(main())
