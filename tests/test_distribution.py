"""The merged distribution must run independently of the working repository."""
from pathlib import Path
from zipfile import ZipFile
import os
import subprocess
import sys
import package


def test_distribution_imports_runtime_and_contains_only_distributable_files(tmp_path):
    archive = package.build(target=tmp_path/'bundle.zip')
    destination = tmp_path/'extracted'
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert not any(Path(name).name in ('.env', '.DS_Store') or
                       any(part in ('.git', 'data', '.venv', 'node_modules', '__pycache__') for part in Path(name).parts)
                       for name in names)
        bundle.extractall(destination)
    root = destination/'agent_bot'
    code = '''
from pathlib import Path
import main, webapp, meeting, love_gift, wedding
from PIL import ImageFont
from web_common import STATIC
root=Path.cwd()
assert Path(main.__file__).resolve().parent==root
assert len(meeting.PLANS)==5
assert (root/'react_src/designs.json').is_file()
for name in ('gift-serif.ttf','tulips.webp','app.js','style.css','index.html'):
    assert (STATIC/name).is_file(),name
for font in (root/'wedding_assets').glob('*.ttf'):
    ImageFont.truetype(str(font),24)
assert len(list((root/'wedding_assets').glob('*.ttf')))==4
html=(STATIC/'index.html').read_text()
assert './assets/app.js?v=' in html and './assets/style.css?v=' in html
print('isolated distribution imports and assets PASS')
'''
    result = subprocess.run([sys.executable, '-c', code], cwd=root,
                            env={**os.environ, 'PYTHONPATH': '', 'PYTHONDONTWRITEBYTECODE': '1'},
                            text=True, capture_output=True)
    assert result.returncode == 0, result.stdout + result.stderr
