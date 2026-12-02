import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("check-wiring.sh").resolve()

class WiringTests(unittest.TestCase):
    def test_mocked_rpc(self):
        with tempfile.TemporaryDirectory() as tmp:
            mock = Path(tmp) / "cast"
            mock.write_text("""#!/usr/bin/env python3
import os,sys
a=sys.argv[1:]
rpc=a[a.index('--rpc-url')+1]
if a[0]=='chain-id':
    print({'origin':84532,'omni':5318007,'destination':1301}[rpc])
elif a[0]=='code':
    print('0x6000')
elif a[0]=='call':
    key=a[2].split('(')[0]
    mapping={'owner':'SIGNER_ADDRESS','origin':'ORIGIN_ADDRESS','watchedUser':'WATCHED_USER','threshold':'THRESHOLD','recipient':'DESTINATION_ADDRESS','reactor':'REACTOR_ADDRESS','token':'ORIGIN_ADDRESS','wallet':'WATCHED_USER','minimum':'THRESHOLD'}
    values={'incoming':os.environ.get('MOCK_INCOMING','true'),'originChain':'84532','destinationChain':'1301','systemAddress':'0x'+'88'*20,'proxy':'0x775c9B990ADe401060B78D0e98684eEf8d2466C1'}
    if key==os.environ.get('FAIL_GETTER'):
        sys.exit(7)
    if key==os.environ.get('BAD_GETTER'):
        print('0')
    else:
        print('0x'+'00'*20 if key=='recipient' and os.environ.get('UNACTIVATED') else os.environ[mapping[key]] if key in mapping else values[key])
else:
    sys.exit(2)
""")
            mock.chmod(0o700)
            env=dict(os.environ,PATH=tmp+os.pathsep+os.environ['PATH'],ORIGIN_RPC='origin',OMNI_RPC='omni',DESTINATION_RPC='destination',THRESHOLD='100')
            for i,key in enumerate(('ORIGIN_ADDRESS','REACTOR_ADDRESS','DESTINATION_ADDRESS','SIGNER_ADDRESS','WATCHED_USER'),1):
                env[key]='0x'+format(i,'040x')
            def run(*args,**extra):
                return subprocess.run(['bash',str(SCRIPT),*args],env=dict(env,**extra),capture_output=True,text=True)
            self.assertEqual(run().returncode,0)
            self.assertEqual(run('--before-activation',UNACTIVATED='1').returncode,0)
            self.assertNotEqual(run('--before-activation').returncode,0)
            self.assertNotEqual(run(UNACTIVATED='1').returncode,0)
            self.assertEqual(run(AUTOMATION_KIND='erc20_transfer',TRANSFER_DIRECTION='incoming').returncode,0)
            self.assertEqual(run(AUTOMATION_KIND='erc20_transfer',TRANSFER_DIRECTION='outgoing',MOCK_INCOMING='false').returncode,0)
            self.assertNotEqual(run(AUTOMATION_KIND='erc20_transfer',TRANSFER_DIRECTION='outgoing').returncode,0)
            for extra in ({'BAD_GETTER':'recipient'},{'BAD_GETTER':'threshold'},{'FAIL_GETTER':'owner'},{'ORIGIN_RPC':'destination'}):
                with self.subTest(extra=extra):
                    self.assertNotEqual(run(**extra).returncode,0)
