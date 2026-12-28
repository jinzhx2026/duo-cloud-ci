from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import stat
import unittest
import observe_inert as p
from derive import derive

PROJ="synthetic-codemagic-project"
DIGEST=sha256(PROJ.encode()).hexdigest()
COMMIT="a"*40
ENV={"CI":"true","CM_BRANCH":p.BRANCH,"CM_WORKFLOW_NAME":p.WORKFLOW,
     "CM_COMMIT":COMMIT,"CM_PROJECT_ID":PROJ}

def info(mode=stat.S_IFDIR|0o755,uid=0,ino=2):
    return SimpleNamespace(st_mode=mode,st_uid=uid,st_dev=1,st_ino=ino,st_ctime_ns=1)

class Test(unittest.TestCase):
    def test_generator_integrity(self):
        raw=Path("predecessor.py").read_bytes()
        self.assertEqual(derive(raw),Path("observe_inert.py").read_text())
        with self.assertRaises(ValueError):derive(raw+b"\n")
    def test_only_exact_scope(self):
        def scope(e=ENV,system="Darwin",machine="arm64",uid=501,project=DIGEST,commit=COMMIT):
            return p.codemagic_scope(e,system,machine,uid,project_sha=project,exact_commit=commit)
        self.assertTrue(scope())
        for e in (dict(ENV,CM_PROJECT_ID="other"),dict(ENV,CM_COMMIT="b"*40),
                  dict(ENV,CM_BRANCH="main"),dict(ENV,CM_PULL_REQUEST_NUMBER="1"),
                  dict(ENV,CM_WORKFLOW_NAME="other"),{}):
            self.assertFalse(scope(e))
        self.assertFalse(scope(uid=0))
        self.assertFalse(scope(machine="x86_64"))
        self.assertFalse(scope(project="placeholder"))
        self.assertFalse(scope(commit="placeholder"))
    def test_default_denies_before_metadata(self):
        with patch.object(p,"walk",side_effect=AssertionError):
            self.assertEqual(p.observe_once(project_sha="",exact_commit=""),("CODEMAGIC-XCODE-DIR-HOST-HOLD",1))
    def test_apps_group_writable_stops(self):
        o=info()
        with patch.object(p.os,"open",return_value=5) as op,patch.object(p.os,"fstat",return_value=o),\
             patch.object(p.os,"stat",return_value=info(stat.S_IFDIR|0o775)),patch.object(p.os,"close"):
            self.assertEqual(p.walk(),"XCODE-DIR-APPLICATIONS-GROUP-WRITABLE")
            op.assert_called_once_with("/",p.FLAGS)
    def test_literal_documented_path_not_github_alias(self):
        o=info()
        with patch.object(p.os,"open",side_effect=(5,6,7,8,9)) as op,patch.object(p.os,"fstat",return_value=o),\
             patch.object(p.os,"stat",return_value=o),patch.object(p.os,"close"):
            self.assertEqual(p.walk(),"XCODE-DIR-CHAIN-POSIX-OK")
            self.assertEqual([k.args[0] for k in op.call_args_list],["/","Applications","Xcode-27.3.app","Contents","Developer"])
    def test_alias_classified_without_follow(self):
        o=info()
        with patch.object(p.os,"open",side_effect=(5,6)) as op,patch.object(p.os,"fstat",return_value=o),\
             patch.object(p.os,"stat",side_effect=(o,o,info(stat.S_IFLNK|0o777))) as st,patch.object(p.os,"close"),\
             patch.object(p.os,"readlink",side_effect=AssertionError):
            self.assertEqual(p.walk(),"XCODE-DIR-BUNDLE-SYMLINK")
            self.assertEqual(op.call_count,2)
            self.assertFalse(st.call_args.kwargs["follow_symlinks"])
