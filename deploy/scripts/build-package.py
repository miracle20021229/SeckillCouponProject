#!/usr/bin/env python3
"""Build a portable deployment archive without copying local credentials."""
from pathlib import Path
import argparse
import datetime
import hashlib
import shutil
import subprocess
import tarfile
import zipfile


def main():
    deploy = Path(__file__).resolve().parent.parent
    repo = deploy.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-build', action='store_true', help='Use an existing cloud-package JAR.')
    args = parser.parse_args()
    if not args.skip_build:
        subprocess.run(['bash', str(deploy / 'scripts/build-app.sh')], check=True)
    jar = deploy / 'app/sky-server-1.0-SNAPSHOT.jar'
    if not jar.is_file():
        raise SystemExit('Missing deploy/app JAR. Run build-app.sh first.')
    with zipfile.ZipFile(jar) as archive:
        if any(name.endswith('/application-dev.yml') for name in archive.namelist()):
            raise SystemExit('Refusing to package application-dev.yml. Rebuild with cloud-package.')
    out = repo / 'target'
    out.mkdir(exist_ok=True)
    stage = out / ('sky-deploy-full-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    shutil.copytree(deploy, stage, ignore=shutil.ignore_patterns('*.env', '__pycache__', '.DS_Store'))
    # Refresh SQL from its source of truth, not a potentially stale deployment copy.
    for name in ['01_sky_take_out.sql', '02_seckill_coupon.sql']:
        shutil.copy2(repo / 'sql/init' / name, stage / 'config/mysql/init' / name)
    subprocess.run(['python3', str(stage / 'scripts/init-env.py')], check=True)
    # IDEA absolute paths are machine-specific; regenerate on the destination when needed.
    (stage / 'env/idea.env').unlink()
    rows = []
    for path in sorted(stage.rglob('*')):
        if path.is_file() and path.name != 'MANIFEST.sha256':
            rows.append(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + path.relative_to(stage).as_posix())
    (stage / 'MANIFEST.sha256').write_text('\n'.join(rows) + '\n')
    archive = stage.with_name(stage.name + '.tar.gz')
    with tarfile.open(archive, 'w:gz') as stream:
        stream.add(stage, arcname=stage.name)
    archive.chmod(0o600)
    print('Archive (contains new private credentials):', archive)
    print('SHA256:', hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
