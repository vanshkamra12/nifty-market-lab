"""Selected-pattern publication guard: tracked artifacts, symlinks and provenance.

Never prints matched secret contents. This is not a comprehensive secret detector.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess

MAX_BYTES = 5_000_000
MAX_EXPANDED = 20_000_000
ALLOWED = {'.py', '.md', '.json', '.toml', '.html', '.mjs', '.css', '.svg', '.yml', '.jpg', '.png'}
NAMES = {'.gitignore', '.nojekyll', 'LICENSE'}
PATHS = {'experiments/stream-risk-v1/requirements.txt'}   # allowed by exact path, like COMPRESSED
COMPRESSED = {'experiments/stream-risk-v1/dataset.csv.gz', 'experiments/stream-risk-v1/predictions.csv.gz'}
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


def candidates(root: Path) -> list[Path]:
    try:
        top = subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], cwd=root,
                                      stderr=subprocess.DEVNULL, text=True).strip()
        if Path(top).resolve() == root:
            names = subprocess.check_output(['git', 'ls-files', '--cached', '--others',
                                              '--exclude-standard', '-z'], cwd=root).decode().split('\0')
            return [root/name for name in sorted(set(names)) if name]
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    # Path.rglob does not follow directory symlinks; inspect them before is_file.
    return [p for p in sorted(root.rglob('*')) if p.is_symlink() or p.is_file()]


def scan(root: Path) -> tuple[int, list[tuple[str, str]]]:
    root = root.resolve()
    files, issues = candidates(root), []
    for path in files:
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            issues.append((relative, 'symlink'))
            continue
        if not path.is_file():
            issues.append((relative, 'missing-file'))
            continue
        if path.stat().st_size > MAX_BYTES:
            issues.append((relative, 'oversize-file'))
            continue
        if relative not in COMPRESSED | PATHS and path.suffix not in ALLOWED and path.name not in NAMES:
            issues.append((relative, 'unexpected-file-type'))
        if path.suffix in {'.png', '.jpg'}:
            continue  # screenshots require separate visual inspection
        try:
            if relative in COMPRESSED:
                with gzip.open(path, 'rb') as stream:
                    data = stream.read(MAX_EXPANDED + 1)
                if len(data) > MAX_EXPANDED:
                    issues.append((relative, 'expanded-oversize'))
                    continue
                contents = data.decode()
            else:
                contents = path.read_text()
        except (UnicodeDecodeError, OSError, EOFError):
            issues.append((relative, 'invalid-text-or-compression'))
            continue
        issues.extend((relative, name) for name, pattern in RULES.items() if pattern.search(contents))
    manifest = root/'provenance.json'
    if manifest.is_file() and not manifest.is_symlink():
        try:
            for entry in json.loads(manifest.read_text())['files']:
                if 'public_sha256' not in entry:
                    continue
                target = root/entry['public']
                if (not target.resolve().is_relative_to(root) or target.is_symlink()
                        or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != entry['public_sha256']):
                    issues.append(('provenance.json', 'public-hash-mismatch'))
        except (KeyError, ValueError, TypeError, OSError):
            issues.append(('provenance.json', 'invalid-provenance'))
    return len(files), issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    count, issues = scan(args.root)
    if issues:
        for relative, reason in issues:
            print(f'BLOCKED: {relative}: {reason}')
        return 1
    print(f'Public export guard: {count} files checked; no selected-pattern findings; provenance checked when present.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
