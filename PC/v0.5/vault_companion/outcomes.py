import os
import secrets


class Outcomes:
    def __init__(self, pair_store):
        self.store = pair_store

    def path(self, serial):
        return self.store.path(serial).with_suffix('.pending')

    def required(self, serial):
        return os.path.lexists(self.path(serial))

    def sync_directory(self):
        descriptor = os.open(self.store.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    def mark(self, serial):
        directory = self.store.directory
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.is_symlink() or directory.stat().st_uid != os.getuid():
            raise OSError('Unsafe outcome directory')
        os.chmod(directory, 0o700)
        temporary = directory / ('.outcome-' + secrets.token_hex(16))
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'w') as handle:
                handle.write('CHECK_PICO\n')
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path(serial))
            self.sync_directory()
        finally:
            temporary.unlink(missing_ok=True)

    def clear(self, serial):
        if self.required(serial):
            self.path(serial).unlink()
            self.sync_directory()
        if self.required(serial):
            raise OSError('Outcome not cleared')
