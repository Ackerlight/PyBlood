"""Prepare a Blood build directory for the generated unit."""
from pathlib import Path
import os
import tempfile
import sys

def publish(target, data):
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError("expected regular package output")
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        staged = Path(folder) / target.name
        staged.write_bytes(data)
        os.replace(staged, target)


def configure(directory):
    directory = Path(directory)
    source = (directory/"main.blood").read_text()
    ffi = ""
    if "priv extern service Native {" in source:
        publish(directory/"native.c", Path(__file__).with_name("native.c").read_bytes())
        flags = 'c_flags:["-I/opt/homebrew/include"],ld_flags:["-L/opt/homebrew/lib"],' if Path("/opt/homebrew/include").is_dir() else ""
        ffi = ', ffi:Ffi {symbols:["pyb_*"],common:Link {' + flags + 'c_sources:["native.c"],libs:["sqlite3","json-c","pcre2-8"]}}'
    publish(directory/"package.blood", ('Package { name:"translated", version:"0.1.0",entry:"translated.main"'+ffi+' }\n').encode())

if __name__ == "__main__":
    configure(sys.argv[1])
