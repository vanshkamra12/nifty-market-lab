"""Best-effort public export guard; prints file names and rule names, never matches."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git', '.venv', '__pycache__', '.pytest_cache', 'build', 'dist', 'node_modules'}
ALLOWED = {'.py', '.md', '.json', '.toml', '.html', '.mjs', '.css', '.svg', '.yml', '.png', '.jpg'}
RULES = {
    'private-key': re.compile(r'-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----'),
    'hf-token': re.compile(r'\bhf_[A-Za-z0-9]{20,}\b'),
    'github-token': re.compile(r'\bgh[pousr]_[A-Za-z0-9]{20,}\b'),
    'github-fine-token': re.compile(r'\bgithub_pat_[A-Za-z0-9_]{20,}\b'),
    'cloud-identity': re.compile(r'\bocid1\.[a-z]'),
    'personal-path': re.compile('/' + r'Users/[^/\s]+/'),
    'network-address': re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b'),
    'credential-assignment': re.compile(r'(?i)(?:api_key|access_token|password|secret)\s*[=:]\s*[\"\'][A-Za-z0-9_+/=-]{16,}[\"\']'),
}
issues = []
count = 0
for path in sorted(ROOT.rglob('*')):
    relative = path.relative_to(ROOT)
    if any(part in SKIP or part.endswith('.egg-info') for part in relative.parts) or not path.is_file():
        continue
    count += 1
    if path.is_symlink():
        issues.append((str(relative), 'symlink'))
        continue
    if path.suffix not in ALLOWED and path.name not in {'.gitignore', '.nojekyll', 'LICENSE'}:
        issues.append((str(relative), 'unexpected-file-type'))
    if path.stat().st_size > 5_000_000:
        issues.append((str(relative), 'oversize-file'))
    if path.suffix in {'.png', '.jpg'}:
        continue  # screenshot requires separate visual inspection
    try:
        contents = path.read_text()
    except UnicodeDecodeError:
        issues.append((str(relative), 'unexpected-binary'))
        continue
    for name, pattern in RULES.items():
        if pattern.search(contents):
            issues.append((str(relative), name))
if issues:
    for relative, reason in issues:
        print(f'BLOCKED: {relative}: {reason}')
    sys.exit(1)
print(f'Public export guard: {count} files checked; no selected-pattern findings.')
