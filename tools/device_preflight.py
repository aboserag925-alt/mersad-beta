#!/usr/bin/env python3
"""Isolated acceptance evidence. Reads no live config and uses loopback fixtures only."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]

def source_fingerprint(root=ROOT):
    paths=[root/"demo_local.py",root/"pyproject.toml"]
    for directory in ("server","mersad_sdk","tests","tools"):
        paths.extend(p for p in (root/directory).rglob("*") if p.is_file() and "__pycache__" not in p.parts
                     and p.suffix.lower() in {".py",".js",".cjs",".css",".html",".webmanifest",".png",".sh"})
    digest=hashlib.sha256()
    for path in sorted(paths,key=lambda p:p.relative_to(root).as_posix()):
        data=path.read_bytes()
        if path.suffix.lower()!=".png":
            data=data.replace(b"\r\n",b"\n")
        digest.update(path.relative_to(root).as_posix().encode()+b"\0"+hashlib.sha256(data).digest())
    return digest.hexdigest()

def isolated_environment():
    return {k:v for k,v in os.environ.items() if not k.upper().startswith("MERSAD_")}

def run_check(label,args,timeout):
    try:
        result=subprocess.run([sys.executable,*args],cwd=ROOT,env=isolated_environment(),
                              capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"check":label,"status":"timeout"}
    except OSError:
        return {"check":label,"status":"unavailable"}
    evidence=result.stdout+"\n"+result.stderr
    report={"check":label,"status":"pass" if result.returncode==0 else "fail"}
    if result.returncode==0:
        match=re.search(r"Ran (\d+) tests?",evidence)
        if match:report["tests"]=int(match.group(1))
    else:
        report["exit_code"]=result.returncode
    # Never echo process output, paths, environment or credentials into a report.
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-mcp",action="store_true",help="Fail if the optional installed MCP package is unavailable")
    args=parser.parse_args()
    results=[
        run_check("disposable_demo",["demo_local.py","--self-test"],30),
        run_check("http_sdk_and_migration",["-m","unittest","discover","-s","tests","-v"],180)
    ]
    if importlib.util.find_spec("mcp") is not None:
        results.append(run_check("mcp_stdio",["tests/mcp-smoke.py"],60))
    else:
        results.append({"check":"mcp_stdio","status":"unavailable" if args.require_mcp else "skipped"})
    passed=all(x["status"] in {"pass","skipped"} for x in results)
    print(json.dumps({"schema_version":1,"scope":"isolated_loopback_only","os":platform.system(),
        "architecture":platform.machine(),"python":platform.python_version(),"source_fingerprint_sha256":source_fingerprint(),
        "checks":results,"overall":"pass" if passed else "fail","physical_phone":"not_tested",
        "live_agent_connections":"not_tested","notifications":"not_tested"},indent=2))
    return 0 if passed else 1

if __name__=="__main__":
    raise SystemExit(main())
