import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path


class FirmwareUpdate:
    def __init__(self, archive, target):
        self.temporary = tempfile.TemporaryDirectory(prefix='pico-vault-update-')
        self.target = str(target)
        try:
            self.release = self.prepare(Path(archive))
        except Exception:
            self.close()
            raise

    def prepare(self, path):
        root = Path(self.temporary.name)
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(i.file_size for i in entries) > 32 * 1024 * 1024:
                raise ValueError('Firmware ZIP is too large')
            boots = [i.filename for i in entries if i.filename.endswith('/firmware/boot.py')]
            if len(boots) != 1:
                raise ValueError('Choose a firmware ZIP with one firmware/boot.py')
            firmware = Path(boots[0]).parent
            names = {i.filename for i in entries}
            if str(firmware / 'code.py') not in names:
                raise ValueError('Firmware code.py is missing')
            selected = set()
            for info in entries:
                name = Path(info.filename)
                if name.is_absolute() or '..' in name.parts or stat.S_ISLNK(info.external_attr >> 16):
                    raise ValueError('Unsafe firmware ZIP path')
                if info.is_dir() or not name.is_relative_to(firmware):
                    continue
                relative = name.relative_to(firmware)
                if relative in selected:
                    raise ValueError('Duplicate firmware ZIP entry')
                selected.add(relative)
                destination = root / 'firmware' / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(archive.read(info))
        shutil.copyfile(Path(__file__).with_name('firmware-update.sh'), root / 'update.sh')
        return root

    def run(self, install=False):
        command = ['bash', str(self.release / 'update.sh'), '--target', self.target]
        if not install:
            command.append('--dry-run')
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
        if result.returncode:
            raise RuntimeError(result.stdout.strip() or 'Maintenance update could not complete')
        return result.stdout.strip()

    def close(self):
        self.temporary.cleanup()
