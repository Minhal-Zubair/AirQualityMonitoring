#!/usr/bin/env python3
"""Read-only M0 repository structure and secret-hygiene verification."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    'README.md','PROJECT_SPECIFICATION.md','PROJECT_STATUS.md','HANDOFF.md',
    'DECISIONS.md','versions.md','.gitignore','.env.example','MANIFEST.txt',
    'docs/architecture.md','docs/data-sources.md','docs/setup-guide.md',
    'docs/testing-plan.md','docs/reference-repository-review.md',
    'scripts/verify_environment.py','scripts/validate_sources.py'
]
REQUIRED_DIRS = [
    'docs','data/samples','data/raw','data/processed','data/historical',
    'data/benchmarks','data/checkpoints','reports','backend/app/api',
    'backend/app/core','backend/app/schemas','backend/app/services',
    'backend/app/repositories','backend/tests','collectors',
    'infrastructure/kafka','infrastructure/scripts','spark/jobs',
    'spark/experiments','frontend'
]
errors=[]
for item in REQUIRED_FILES:
    if not (ROOT/item).is_file(): errors.append(f'Missing file: {item}')
for item in REQUIRED_DIRS:
    if not (ROOT/item).is_dir(): errors.append(f'Missing directory: {item}')
gitignore=(ROOT/'.gitignore').read_text(encoding='utf-8') if (ROOT/'.gitignore').exists() else ''
for rule in ['.env','data/raw/**','data/processed/**','data/checkpoints/**','*.db']:
    if rule not in gitignore: errors.append(f'Missing .gitignore rule: {rule}')
if (ROOT/'.env').exists(): errors.append('Unexpected .env file exists; remove it before committing.')
if errors:
    print('M0 CHECK: FAIL')
    print('\n'.join(f'- {e}' for e in errors))
    sys.exit(1)
print('M0 CHECK: PASS')
print(f'Files checked: {len(REQUIRED_FILES)} | Directories checked: {len(REQUIRED_DIRS)}')
print('Secret hygiene baseline: PASS (no .env file present; real credentials must remain untracked).')
