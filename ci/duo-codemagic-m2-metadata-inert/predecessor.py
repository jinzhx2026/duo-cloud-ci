"""Fixed metadata-only scope. Never enters an untrusted component or follows links."""
import os
import platform
import re
import stat
import time

PATH=(("APPLICATIONS","Applications"),
      ("BUNDLE","Xcode_27.3_Release_Candidate.app"),
      ("CONTENTS","Contents"),
      ("DEVELOPER","Developer"))
FLAGS=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
ROLES=frozenset(("ROOT",*(role for role,_ in PATH)))
CATEGORIES=frozenset(("MISSING","SYMLINK","NONDIR","OWNER","WORLD-WRITABLE",
                      "GROUP-WRITABLE","MOVED","STAT-ERROR","OPEN-ERROR","TIME"))
REPO="jinzhx2026/duo-reader"
REF="refs/heads/codex/shelf-atlas-273"

def marker(role,category):
    if role not in ROLES or category not in CATEGORIES:return "XCODE-DIR-INTERNAL-HOLD"
    return "XCODE-DIR-"+role+"-"+category

def finding(s):
    if stat.S_ISLNK(s.st_mode):return "SYMLINK"
    if not stat.S_ISDIR(s.st_mode):return "NONDIR"
    if s.st_uid!=0:return "OWNER"
    if s.st_mode&0o002:return "WORLD-WRITABLE"
    if s.st_mode&0o020:return "GROUP-WRITABLE"
    return None

def identity(s):
    return s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_ctime_ns

def walk():
    start=time.monotonic()
    role="ROOT"
    fd=None
    candidate=None
    try:
        fd=os.open("/",FLAGS)
        root=os.fstat(fd)
        status=finding(root)
        if status:return marker(role,status)
        for role,name in PATH:
            if time.monotonic()-start>=4:return marker(role,"TIME")
            try:initial=os.stat(name,dir_fd=fd,follow_symlinks=False)
            except FileNotFoundError:return marker(role,"MISSING")
            except OSError:return marker(role,"STAT-ERROR")
            status=finding(initial)
            if status:return marker(role,status)
            try:candidate=os.open(name,FLAGS,dir_fd=fd)
            except OSError:return marker(role,"OPEN-ERROR")
            try:
                opened=os.fstat(candidate)
                final=os.stat(name,dir_fd=fd,follow_symlinks=False)
            except OSError:return marker(role,"STAT-ERROR")
            if identity(initial)!=identity(opened) or identity(initial)!=identity(final):
                return marker(role,"MOVED")
            status=finding(opened)
            if status:return marker(role,status)
            os.close(fd)
            fd,candidate=candidate,None
        return "XCODE-DIR-CHAIN-POSIX-OK" if time.monotonic()-start<4 else marker(role,"TIME")
    except OSError:
        return marker(role,"OPEN-ERROR")
    finally:
        if candidate is not None:os.close(candidate)
        if fd is not None:os.close(fd)

def observed(environment,system,machine,uid):
    return (uid!=0 and system=="Darwin" and machine=="arm64"
            and environment.get("RUNNER_ENVIRONMENT")=="github-hosted"
            and environment.get("RUNNER_OS")=="macOS" and environment.get("RUNNER_ARCH")=="ARM64"
            and environment.get("GITHUB_REPOSITORY")==REPO and environment.get("GITHUB_REF")==REF
            and environment.get("GITHUB_EVENT_NAME")=="push" and environment.get("GITHUB_RUN_ATTEMPT")=="1"
            and re.fullmatch(r"[0-9a-f]{40}",environment.get("GITHUB_SHA","")) is not None)

def execute():
    if not observed(os.environ,platform.system(),platform.machine(),os.getuid()):
        print("XCODE-DIR-HOST-HOLD")
        return 1
    result=walk()
    print(result)
    return 0
