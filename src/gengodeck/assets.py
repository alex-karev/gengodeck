# Local and downloaded media, including the platform-specific user cache.
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.request import Request, urlopen

import cairosvg
from PIL import Image
from platformdirs import user_cache_path

CACHE = user_cache_path('gengodeck', appauthor=False)


# Make local or remote presentation media available for the current language.
def resolve_asset(spec, locale):
    source = spec['source'].replace('{locale}', locale)
    is_video = spec['type'] == 'video'
    if spec['type'] == 'file' or (is_video and '://' not in source):
        return Path(source).expanduser().resolve()
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / hashlib.sha256(source.encode('utf-8')).hexdigest()
    if target.is_file():
        return target
    request = Request(source, headers={'User-Agent': 'gengodeck/0.1.0'})
    tmp = None
    try:
        with urlopen(request, timeout=30) as response:
            if response.status != 200:
                raise ValueError(f'Asset URL returned HTTP {response.status}: {source}')
            if response.geturl().split(':', 1)[0] not in ('http', 'https'):
                raise ValueError('Image redirect must remain HTTP(S)')
            with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as stream:
                tmp = Path(stream.name)
                total = 0
                while chunk := response.read(65536):
                    total += len(chunk)
                    limit = (256 if is_video else 32) * 1024 * 1024
                    if total > limit:
                        raise ValueError(f'Asset download exceeds {limit // 1048576} MiB')
                    stream.write(chunk)
        if is_video:
            probe_video(tmp)
        else:
            image_bytes(str(tmp))  # Validate before committing a cache entry.
        os.replace(tmp, target)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return target


# Provide an embeddable picture while rejecting unreadable image files.
@lru_cache(maxsize=32)
def image_bytes(path):
    path = Path(path)
    blob = path.read_bytes()
    # Cached URLs have no extension. Sniff content, not the filename.
    if b'<svg' in blob[:4096].lower():
        return cairosvg.svg2png(bytestring=blob, url=str(path), scale=2)
    with Image.open(BytesIO(blob)) as im:
        im.verify()
    return blob


# Require a readable video stream before accepting a movie asset.
@lru_cache(maxsize=32)
def probe_video(path):
    result = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'stream=width,height', '-of', 'json', str(path)],
        check=True, capture_output=True, text=True)
    streams = json.loads(result.stdout).get('streams', [])
    if not streams or not streams[0].get('width') or not streams[0].get('height'):
        raise ValueError(f'No video stream: {path}')
    return streams[0]['width'], streams[0]['height']

