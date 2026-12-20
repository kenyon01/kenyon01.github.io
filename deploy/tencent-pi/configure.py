"""Provision the systemd credential from stdin or an interactive password prompt."""
from getpass import getpass
import os
from pathlib import Path
import sys
import tempfile

folder = Path('/etc/blog-pi')
folder.mkdir(mode=0o700, exist_ok=True)
key = (getpass('DeepSeek API key: ') if sys.stdin.isatty() else sys.stdin.read()).strip()
if not key.startswith('sk-') or not key[3:].isalnum():
    raise SystemExit('Invalid DeepSeek credential')
with tempfile.NamedTemporaryFile(mode='w', dir=folder, delete=False) as tmp:
    tmp.write(key)
os.replace(tmp.name, folder / 'deepseek.key')
