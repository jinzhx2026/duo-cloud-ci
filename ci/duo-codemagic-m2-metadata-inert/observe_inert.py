"""Fixed metadata-only scope. Never enters an untrusted component or follows links."""
import hashlib
import os
import platform
import re
import stat
import time

PATH=(("APPLICATIONS","Applications"),
      ("BUNDLE","Xcode-27.3.app"),
      ("CONTENTS","Contents"),
      ("DEVELOPER","Developer"))
FLAGS=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
ROLES=frozenset(("ROOT",*(role for role,_ in PATH)))
CATEGORIES=frozenset(("MISSING","SYMLINK","NONDIR","OWNER","WORLD-WRITABLE",
                      "GROUP-WRITABLE","MOVED","STAT-ERROR","OPEN-ERROR","TIME"))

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

WORKFLOW="Duo M2 Xcode directory metadata only"
BRANCH="codex/codemagic-m2-path-observer-273"

def codemagic_scope(e,system,machine,uid,*,project_sha,exact_commit):
    # Binding values are deliberately required, not defaulted or mutable account settings.
    if (type(project_sha) is not str or re.fullmatch(r"[a-f0-9]{64}",project_sha) is None
        or type(exact_commit) is not str or re.fullmatch(r"[a-f0-9]{40}",exact_commit) is None
        or uid==0 or system!="Darwin" or machine!="arm64" or e.get("CI")!="true"
        or e.get("CM_BRANCH")!=BRANCH or e.get("CM_WORKFLOW_NAME")!=WORKFLOW
        or e.get("CM_COMMIT")!=exact_commit or e.get("CM_PULL_REQUEST_NUMBER")):
        return False
    project=e.get("CM_PROJECT_ID","")
    if type(project) is not str or not 1<=len(project)<=128 or not project.isascii():
        return False
    return hashlib.sha256(project.encode("ascii")).hexdigest()==project_sha

def observe_once(*,project_sha,exact_commit):
    # No call at import, no defaults, CLI or workflow included.
    if not codemagic_scope(os.environ,platform.system(),platform.machine(),os.getuid(),
                           project_sha=project_sha,exact_commit=exact_commit):
        return ("CODEMAGIC-XCODE-DIR-HOST-HOLD",1)
    outcome=walk()
    return ("CODEMAGIC-"+outcome,0)
