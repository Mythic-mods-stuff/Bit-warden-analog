import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description='Pico Vault Companion v0.11: encrypted backup/restore, typing profiles and guided firmware updates')
    parser.add_argument('--demo', action='store_true', help='preview without opening a serial port')
    args = parser.parse_args()
    from vault_companion.gtk_check import diagnose
    gtk_error = diagnose()
    if gtk_error:
        print(gtk_error, file=sys.stderr)
        return 1
    from vault_companion.ui import CompanionApplication
    return CompanionApplication(args.demo).run([])


if __name__ == '__main__':
    raise SystemExit(main())
