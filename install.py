"""Install a user skill without editing Codex configuration."""
import json
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile

os.umask(0o077)
base = Path.home() / '.codex'
source = Path(__file__).resolve().parent / 'project-continuity'
dest = base / 'skills' / source.name
data = base / source.name
names = ('SKILL.md', 'references/commands.md', 'references/commands.ru.md',
         'scripts/continuity.py')
action = sys.argv[1:] or ['install']
if action == ['hooks']:
    command = shlex.join([sys.executable, '-I', '-B', str(dest / names[-1]), 'hook'])
    events = ['SessionStart', 'UserPromptSubmit', 'PreCompact', 'Stop']
    print(json.dumps({'hooks': {k: [{'hooks': [{'type': 'command', 'command': command,
                                                'timeout': 5}]}] for k in events}}, indent=2))
elif action == ['uninstall']:
    if dest.is_symlink() or not dest.is_dir():
        sys.exit('No regular installation directory')
    actual = {str(f.relative_to(dest)) for f in dest.rglob('*') if not f.is_dir()}
    if (actual != set(names) or any(f.is_symlink() for f in dest.rglob('*'))
            or any((dest / f).read_bytes() != (source / f).read_bytes() for f in names)):
        sys.exit('Local changes detected. Review the skill directory manually.')
    archive = Path(tempfile.mkdtemp(dir=base, prefix='disabled-continuity-'))
    dest.rename(archive / source.name)
    print('Skill moved to', archive, 'Data retained.')
elif action == ['install']:
    if os.path.lexists(dest):
        sys.exit('Existing skill left untouched')
    if any((p / '.git').exists() for p in (data, *data.parents)):
        sys.exit('Choose a home directory outside Git')
    if data.is_symlink():
        sys.exit('Refusing linked storage')
    dest.parent.mkdir(parents=True, exist_ok=True)
    data.mkdir(mode=0o700, exist_ok=True)
    if data.stat().st_mode & 0o077 or data.stat().st_uid != os.getuid():
        sys.exit('Check storage owner and permissions')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / source.name
        for name in names:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        stage.rename(dest)
    print('Installed. Start a new Codex session.')
else:
    sys.exit('Usage: python3 install.py [install|hooks|uninstall]')
