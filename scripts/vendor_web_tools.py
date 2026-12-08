#!/usr/bin/env python3
"""The website's own copies of the browser tools for the clock (docs/assets/vendor/), so docs/tools.html and
docs/setup.html work without anyone else's website:

- esp-web-tools (ESPHome, Apache-2.0): installs firmware over USB from Chrome or Edge and shows the clock's logs.
  It is what web.esphome.io is built on.
- @improv-wifi/ble-sdk (Improv Wi-Fi, Apache-2.0): sends a Wi-Fi network and password to the clock over Bluetooth
  (the clock's esp32_improv). It is what improv-wifi.com's "Improv via BLE" button is.

Each package's ready-made browser bundle (dist/web: plain ES modules, nothing loaded from elsewhere) and its LICENSE
are copied from the npm registry at the pinned version, checked against the pinned sha512 (npm's "integrity"). To
upgrade, change VERSION and INTEGRITY below (npm view <name>@<version> dist.integrity), run this, and try both pages
with a clock: the folder is replaced as a whole.

    python3 scripts/vendor_web_tools.py           # fetch and replace
    python3 scripts/vendor_web_tools.py --check   # only check that the copies match the pins
"""
import argparse
import base64
import hashlib
import io
import os
import shutil
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, 'docs', 'assets', 'vendor')

# (npm name, version, integrity, folder under docs/assets/vendor, what the site uses it for)
PACKAGES = [
    ('esp-web-tools', '10.5.2',
     'sha512-i5qsHv1bnrb/9gmKEN7qIaDTMOMy6OctrgFVXStrU2s79erY2Z7IKydveNk0eDhQTarfwyR4eXspOUIF6kYawg==',
     'esp-web-tools', 'install firmware and show logs over USB (tools.html)'),
    ('@improv-wifi/ble-sdk', '2.0.0',
     'sha512-Nn3PJmwJK5qQCNxjspqC3lOtFUKz13Qt1Er1mntfLvt4vrs2HrFrNXdA1BttpikB0+NOyAyy1AZM6mVFn6O5zQ==',
     'improv-ble', 'Wi-Fi over Bluetooth (tools.html, setup.html)'),
]
STAMP = 'VERSION'


def tarball_url(name, version):
    return f'https://registry.npmjs.org/{name}/-/{name.split("/")[-1]}-{version}.tgz'


def fetch(name, version, integrity):
    url = tarball_url(name, version)
    req = urllib.request.Request(url, headers={'User-Agent': 'vendor-web-tools'})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    algo, want = integrity.split('-', 1)
    got = base64.b64encode(hashlib.new(algo, data).digest()).decode()
    if got != want:
        sys.exit(f'{name}@{version}: integrity mismatch ({algo}-{got}), refusing it')
    return data


def members(data):
    """The browser bundle's files and the LICENSE, as (file name, bytes). Only plain files, no folders or links."""
    out = []
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tar:
        for m in tar.getmembers():
            if not m.isfile():
                continue
            if m.name.startswith('package/dist/web/') and m.name.count('/') == 3 and m.name.endswith('.js'):
                out.append((os.path.basename(m.name), tar.extractfile(m).read()))
            elif m.name == 'package/LICENSE':
                out.append(('LICENSE', tar.extractfile(m).read()))
    names = [n for n, _ in out]
    if 'LICENSE' not in names or not any(n.endswith('.js') for n in names):
        sys.exit('the package has no dist/web bundle or no LICENSE')
    return out


def write_readme():
    rows = '\n'.join(f'| `{folder}/` | [{name}](https://www.npmjs.com/package/{name}/v/{version}) {version} | {use} |'
                     for name, version, _, folder, use in PACKAGES)
    text = f"""# Browser tools for the clock

Copies of open-source browser tools, so the website's own pages set up and flash a clock without depending on
anyone else's website. Each folder is the package's ready-made browser bundle (`dist/web`) and its LICENSE (Apache
2.0), unchanged. Written by `scripts/vendor_web_tools.py`: change the versions there, never these files by hand.

| Folder | Package | Used for |
|---|---|---|
{rows}
"""
    with open(os.path.join(VENDOR, 'README.md'), 'w') as f:
        f.write(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--check', action='store_true', help='only check that the copies match the pinned packages')
    args = ap.parse_args()
    bad = 0
    for name, version, integrity, folder, _ in PACKAGES:
        files = members(fetch(name, version, integrity))
        dest = os.path.join(VENDOR, folder)
        if args.check:
            have = sorted(f for f in os.listdir(dest) if f != STAMP) if os.path.isdir(dest) else []
            same = have == sorted(n for n, _ in files) and all(
                open(os.path.join(dest, n), 'rb').read() == b for n, b in files)
            print(f'{name}@{version}: {"matches" if same else "DIFFERS from the pin"}')
            bad += not same
            continue
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        os.makedirs(dest)
        for n, b in files:
            with open(os.path.join(dest, n), 'wb') as f:
                f.write(b)
        with open(os.path.join(dest, STAMP), 'w') as f:
            f.write(f'{name}@{version}\n')
        print(f'{name}@{version}: {len(files)} files -> docs/assets/vendor/{folder}/')
    if not args.check:
        write_readme()
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
