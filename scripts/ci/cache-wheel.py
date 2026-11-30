import concurrent.futures
import hashlib
import json
import pathlib
import sys
import time
import urllib.request
from typing import TypedDict, cast


class Wheel(TypedDict):
    filename: str
    size: int
    url: str
    digests: dict[str, str]


class Metadata(TypedDict):
    urls: list[Wheel]


metadata = cast(
    Metadata,
    json.load(urllib.request.urlopen("https://pypi.org/pypi/" + sys.argv[1] + "/json", timeout=20)),
)
wheel = next(item for item in metadata["urls"] if item["filename"] == sys.argv[2])
size = wheel["size"]
target = pathlib.Path("wheelhouse") / wheel["filename"]
target.parent.mkdir(exist_ok=True)
if (
    target.exists()
    and hashlib.file_digest(target.open("rb"), "sha256").hexdigest() == wheel["digests"]["sha256"]
):
    print("Verified cached wheel")
    raise SystemExit(0)
parts = target.parent / (".parts-" + target.name)
parts.mkdir(exist_ok=True)
chunk = 2 * 1024**2
ranges = [
    (n, start, min(size - 1, start + chunk - 1)) for n, start in enumerate(range(0, size, chunk))
]


def download(item: tuple[int, int, int]) -> None:
    n, start, end = item
    dest = parts / str(n)
    if dest.exists() and dest.stat().st_size == end - start + 1:
        return
    for attempt in range(3):
        try:
            req = urllib.request.Request(wheel["url"], headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=25) as response:
                if (
                    response.status != 206
                    or response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}"
                ):
                    raise RuntimeError("Unexpected range response")
                data = response.read(end - start + 2)
            if len(data) != end - start + 1:
                raise RuntimeError("Incomplete part")
            dest.write_bytes(data)
            return
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1)


with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
    futures = [pool.submit(download, item) for item in ranges]
    for n, result in enumerate(concurrent.futures.as_completed(futures), 1):
        result.result()
        print(f"Wheel chunks: {n}/{len(ranges)}", flush=True)
temp = target.with_suffix(".tmp")
with temp.open("wb") as output:
    for n, _, _ in ranges:
        output.write((parts / str(n)).read_bytes())
with temp.open("rb") as f:
    assert hashlib.file_digest(f, "sha256").hexdigest() == wheel["digests"]["sha256"]
temp.replace(target)
for n, _, _ in ranges:
    (parts / str(n)).unlink()
parts.rmdir()
print("WHEEL_SHA256_VERIFIED", target)
