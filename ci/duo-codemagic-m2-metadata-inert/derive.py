"""Offline source transform. Does not produce a runnable workflow."""
from hashlib import sha256
from pathlib import Path
PRE="1ac78019306b1188e8274276191b09f200d9e4c5cc4b6e78b0222f37a9bb364c"
def derive(old):
    if sha256(old).hexdigest()!=PRE:raise ValueError("observer seal")
    s=old.decode("ascii")
    before=s.split("def observed(",1)[0]
    counts=(before.count('("BUNDLE","Xcode_27.3_Release_Candidate.app")'),
            before.count('REPO="jinzhx2026/duo-reader"\nREF="refs/heads/codex/shelf-atlas-273"\n'))
    if counts!=(1,1):raise ValueError("expected predecessor")
    before=before.replace('("BUNDLE","Xcode_27.3_Release_Candidate.app")','("BUNDLE","Xcode-27.3.app")')
    before=before.replace('REPO="jinzhx2026/duo-reader"\nREF="refs/heads/codex/shelf-atlas-273"\n','')
    before=before.replace("import os\n","import hashlib\nimport os\n",1)
    after=Path("scope_fragment.txt").read_text()
    result=before+after
    if len(result.encode())>8192:raise ValueError("source cap")
    compile(result,"<codemagic-inert>","exec")
    return result
if __name__=="__main__":Path("observe_inert.py").write_text(derive(Path("predecessor.py").read_bytes()))
