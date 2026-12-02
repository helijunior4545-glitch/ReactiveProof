import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parent
SIGNER = "0x" + "11"*20
ORIGIN = "0x" + "22"*20
TX = "0x" + "33"*32

class RecoverOriginTests(unittest.TestCase):
    def test_recovery_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            d=root/"evidence"
            d.mkdir()
            (root/"scripts").mkdir()
            shutil.copy(SCRIPTS/"check_deployment_receipt.py",root/"scripts")
            receipt={"status":"0x1","transactionHash":TX,"from":SIGNER,"contractAddress":ORIGIN,"to":None}
            (d/"origin.json").write_text(json.dumps({"deployedTo":ORIGIN,"transactionHash":TX}))
            (d/"origin.receipt.json").write_text(json.dumps(receipt))
            mock=root/"cast"
            mock.write_text("""#!/usr/bin/env python3
import os,sys
a=sys.argv[1:]
rpc=a[a.index('--rpc-url')+1]
if a[0]=='chain-id':
    print({'origin':84532,'omni':5318007,'destination':1301}[rpc])
elif a[0]=='nonce':
    print(1 if rpc=='origin' or rpc==os.environ.get('BAD_NONCE') else 0)
elif a[0]=='receipt':
    print(os.environ['RECEIPT'])
elif a[0]=='code':
    print(os.environ.get('RUNTIME','0x6000'))
else:
    sys.exit(9)
""")
            mock.chmod(0o700)
            forge=root/"forge"
            forge.write_text("#!/bin/sh\nprintf '0x6000\\n'\n")
            forge.chmod(0o700)
            env=dict(os.environ,PATH=tmp+os.pathsep+os.environ["PATH"],SIGNER_ADDRESS=SIGNER,ORIGIN_RPC="origin",OMNI_RPC="omni",DESTINATION_RPC="destination",RECEIPT=json.dumps(receipt))
            def run(**changes):
                return subprocess.run(["bash",str(SCRIPTS/"recover-origin.sh"),str(d)],cwd=root,env=dict(env,**changes),capture_output=True,text=True)
            result=run()
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout.strip(),ORIGIN)
            for changes in ({"BAD_NONCE":"omni"},{"RUNTIME":"0x6001"},{"RECEIPT":json.dumps(dict(receipt,status="0x0"))},{"RECEIPT":json.dumps(dict(receipt,contractAddress=SIGNER))}):
                with self.subTest(changes=changes):
                    self.assertNotEqual(run(**changes).returncode,0)
            (d/"reactor.json").write_text("{}")
            self.assertNotEqual(run().returncode,0)
