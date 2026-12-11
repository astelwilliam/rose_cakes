$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$backupRoot = Join-Path (Get-Location) ('backups/runtime-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backupRoot | Out-Null
$containerId = docker compose ps -q web
if ($LASTEXITCODE -ne 0 -or -not $containerId) { throw 'Legacy web container is not running.' }
$imageId = docker inspect --format '{{.Image}}' $containerId
if ($LASTEXITCODE -ne 0) { throw 'Cannot identify legacy image.' }
# Quiesce writes to capture database and media at the same point in time.
docker compose stop web
if ($LASTEXITCODE -ne 0) { throw 'Could not stop legacy web service.' }
try {
    docker cp "${containerId}:/data/db.sqlite3" (Join-Path $backupRoot 'db.sqlite3')
    if ($LASTEXITCODE -ne 0) { throw 'Database copy failed.' }
    Copy-Item -LiteralPath 'rose_cakes-master/media' -Destination (Join-Path $backupRoot 'media') -Recurse
} finally {
    docker compose start web
    if ($LASTEXITCODE -ne 0) { throw 'Legacy service restart failed; run docker compose start web.' }
}
Copy-Item -LiteralPath (Join-Path $backupRoot 'db.sqlite3') -Destination (Join-Path $backupRoot 'restore.sqlite3')
$verification = @'
import sqlite3, json, pathlib, hashlib
root = pathlib.Path('/backup')
def inspect(name):
    db = sqlite3.connect(f'file:/backup/{name}?mode=ro', uri=True)
    assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
    assert not db.execute('PRAGMA foreign_key_check').fetchall()
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    counts = {t: db.execute('SELECT COUNT(*) FROM "' + t.replace('"', '""') + '"').fetchone()[0] for t in tables}
    db.close()
    return counts
original, restored = inspect('db.sqlite3'), inspect('restore.sqlite3')
assert original == restored
from PIL import Image
images = 0
for path in (root / 'media').rglob('*'):
    if path.is_file() and path.suffix.lower() in {'.png','.jpg','.jpeg','.webp','.gif'}:
        with Image.open(path) as im: im.verify()
        images += 1
report = {'integrity': 'ok', 'foreign_keys': 'ok', 'restored_counts_match': True, 'table_counts': original, 'images_verified': images}
(root / 'verification.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report))
'@
$verification | docker run --rm -i --network none --mount "type=bind,source=$backupRoot,target=/backup" --entrypoint python $imageId -
if ($LASTEXITCODE -ne 0) { throw 'Isolated restore verification failed.' }
$manifest = Get-ChildItem -LiteralPath $backupRoot -Recurse -File | ForEach-Object {
    [pscustomobject]@{ Path = $_.FullName.Substring($backupRoot.Length + 1); Bytes = $_.Length; SHA256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
}
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $backupRoot 'manifest.json')
Write-Output "Verified backup: $backupRoot"
