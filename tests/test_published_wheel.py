"""Release installer inputs are pinned to the current course version."""
import hashlib
import io
import json
from pathlib import Path

import pytest

from installer import build
from mlcourse import __version__


@pytest.mark.parametrize('case', ['ok', 'wrong-version', 'yanked', 'wrong-host', 'bad-hash'])
def test_release_wheel_selection(monkeypatch, case):
    version = __version__
    payload = b'wheel contents'
    name = f'mlcourse-{version}-py3-none-any.whl'
    url = 'https://files.pythonhosted.org/packages/example/' + name
    file = dict(filename=name, url=url, packagetype='bdist_wheel', yanked=False,
                digests={'sha256': hashlib.sha256(payload).hexdigest()})
    if case == 'wrong-version':
        file['filename'] = 'mlcourse-10.0.0-py3-none-any.whl'
    if case == 'yanked':
        file['yanked'] = True
    if case == 'wrong-host':
        file['url'] = 'https://example.invalid/packages/' + name
    if case == 'bad-hash':
        file['digests']['sha256'] = '0' * 64

    def request(endpoint, **kwargs):
        if endpoint == f'https://pypi.org/pypi/mlcourse/{version}/json':
            return io.BytesIO(json.dumps({'urls': [file]}).encode())
        assert endpoint == url
        return io.BytesIO(payload)

    def validate(path):
        assert case == 'ok'
        assert Path(path).read_bytes() == payload
        return path.name, version

    monkeypatch.setattr(build.urllib.request, 'urlopen', request)
    monkeypatch.setattr(build, 'course_wheel', validate)
    if case == 'ok':
        assert build.published_wheel() == (name, version)
    else:
        with pytest.raises(ValueError):
            build.published_wheel()


def test_dataset_manifest_matches_release_format(tmp_path, monkeypatch):
    from tools import datasets

    manifest = datasets.OUT / 'manifest.json'
    monkeypatch.setattr(datasets, 'OUT', tmp_path)
    datasets.write_manifest(json.loads(manifest.read_text(encoding='utf-8')))
    generated = (tmp_path / manifest.name).read_bytes()
    assert generated == b''.join(line + b'\r\n' for line in generated.splitlines())
    assert generated == manifest.read_bytes()
