import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

spec=importlib.util.spec_from_file_location('guard',Path(__file__).resolve().parents[1]/'scripts/check_publication.py')
guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)


def test_clean_tree_and_synthetic_secret_redaction(tmp_path,capsys):
    (tmp_path/'README.md').write_text('Clean synthetic fixture')
    assert guard.scan(tmp_path)[1]==[]
    secret='hf_'+'X'*30
    (tmp_path/'bad.md').write_text(secret)
    count,issues=guard.scan(tmp_path)
    assert ('bad.md','hf-token') in issues
    assert secret not in repr(issues)


@pytest.mark.parametrize('kind',['file','directory','dangling'])
def test_all_symlinks_are_rejected(tmp_path,kind):
    target=tmp_path/'target'
    if kind=='file': target.write_text('plain')
    if kind=='directory': target.mkdir()
    (tmp_path/'alias').symlink_to(target,target_is_directory=kind=='directory')
    assert ('alias','symlink') in guard.scan(tmp_path)[1]


def test_tracked_ignored_directory_is_not_exempt(tmp_path):
    subprocess.run(['git','init','-q',str(tmp_path)],check=True)
    p=tmp_path/'build';p.mkdir();(p/'bad.md').write_text('hf_'+'Y'*30)
    subprocess.run(['git','add','build/bad.md'],cwd=tmp_path,check=True)
    assert ('build/bad.md','hf-token') in guard.scan(tmp_path)[1]


def test_provenance_tamper_and_oversize_fail(tmp_path):
    p=tmp_path/'a.py';p.write_text('original')
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    (tmp_path/'provenance.json').write_text(json.dumps({'files':[{'public':'a.py','public_sha256':digest}]}))
    assert guard.scan(tmp_path)[1]==[]
    p.write_text('changed')
    assert ('provenance.json','public-hash-mismatch') in guard.scan(tmp_path)[1]
    (tmp_path/'large.md').write_bytes(b'x'*(guard.MAX_BYTES+1))
    assert ('large.md','oversize-file') in guard.scan(tmp_path)[1]
    (tmp_path/'odd.bin').write_text('not expected')
    assert ('odd.bin','unexpected-file-type') in guard.scan(tmp_path)[1]
