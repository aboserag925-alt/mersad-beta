"""Check the CI package file lists, never upload or publish anything."""
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

BLOCKED_SUFFIXES={".sqlite3",".db",".sqlite",".pem",".key",".p12",".pfx",".jks",".keystore"}
BLOCKED_DIRS={".git",".venv","node_modules","__pycache__","demo-artifacts","release-artifacts"}

def validate(paths):
    for entry in paths:
        p=PurePosixPath(entry)
        if p.is_absolute() or ".." in p.parts:
            raise SystemExit("Unsafe archive path")
        if (p.name==".env" or (p.name.startswith(".env.") and p.name!=".env.example")
                or p.suffix.lower() in BLOCKED_SUFFIXES or set(p.parts)&BLOCKED_DIRS):
            raise SystemExit("A private-data or build-artifact path was found in candidate")
    return set(paths)

def main(directory):
    root=Path(directory)
    wheels=list(root.glob("*.whl"))
    sdists=list(root.glob("*.tar.gz"))
    source=list(root.glob("*-source.zip"))
    if len(wheels)!=1 or len(sdists)!=1 or len(source)!=1:
        raise SystemExit("Expected one wheel, one sdist and one source archive")
    with zipfile.ZipFile(wheels[0]) as archive:
        members=validate(archive.namelist())
        for p in ("mersad_sdk/client.py","mersad_sdk/mcp_server.py"):
            if p not in members:raise SystemExit("Missing SDK module")
    with tarfile.open(sdists[0],"r:gz") as archive:
        for member in archive.getmembers():
            if member.issym() or member.islnk():raise SystemExit("Unexpected archive link")
        validate(archive.getnames())
    with zipfile.ZipFile(source[0]) as archive:
        members=validate(archive.namelist())
        for p in ("mersad/demo_local.py","mersad/server/relay.py","mersad/server/web/manifest.webmanifest","mersad/docs/INTEGRATIONS.md","mersad/tools/device_preflight.py","mersad/docs/DEVICE_ACCEPTANCE.md"):
            if p not in members:raise SystemExit("Missing release source")
    print("PASS: archive path safety, expected SDK modules and standalone demo; no listed private-data paths")

if __name__=="__main__":
    main(sys.argv[1])
