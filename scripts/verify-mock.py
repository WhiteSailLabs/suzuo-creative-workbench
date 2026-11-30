"""Offline integrity check; no external providers or credentials required."""
import json
from pathlib import Path
from app.store import MemoryStore

# Projects whose generated images / GLB may still be in production. Missing
# files are reported as warnings instead of failing the check.
PENDING_ASSET_PROJECTS = {'prj_yitong_display'}
root = Path(__file__).resolve().parents[1] / 'mock-data'

store = MemoryStore()
for project_id, workspace in store.workspaces.items():
    assert workspace['versions'], project_id
    artifacts = [a for v in workspace['versions'] for a in v['artifacts']]
    if project_id in PENDING_ASSET_PROJECTS:
        manifest = json.loads((root / project_id / 'data/artifacts.json').read_text(encoding='utf-8'))
        missing = [item['file'] for item in manifest.values() if not (root / project_id / item['file']).is_file()]
        print(project_id, len(workspace['versions']), 'versions;', f"WARNING missing {missing}" if missing else 'all assets present')
        continue
    assert any(a['kind'] == 'image' for a in artifacts), project_id
    assert any(a['kind'] == 'model_glb' for a in artifacts), project_id
    for artifact in artifacts:
        assert Path(artifact['path']).is_file(), artifact['id']
    print(project_id, len(workspace['versions']), 'versions; all assets present')
