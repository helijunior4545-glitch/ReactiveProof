import copy
import json
import tempfile
import unittest
from pathlib import Path
from verify_receipts import verify

def word(n):
    return "0x" + format(n, "064x")

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.env = {"EXPECTED_ID": word(9)}
        self.receipts = {}
        for i, (name, addr, topic, tx) in enumerate([
            ("origin","ORIGIN_ADDRESS","SIGNAL_TOPIC","ORIGIN_TX"),
            ("reactive","REACTOR_ADDRESS","REQUEST_TOPIC","REACTIVE_TX"),
            ("destination","DESTINATION_ADDRESS","ALERT_TOPIC","DESTINATION_TX"),
        ]):
            self.env[addr] = "0x" + format(i+1,"040x")
            self.env[topic] = word(i+20)
            self.env[tx] = word(i+30)
            topics = [self.env[topic], word(7), word(1)] if i == 0 else [self.env[topic],word(9),word(7)]
            data = word(100) + (word(123)[2:] if i == 2 else "")
            self.receipts[name] = {"status":"0x1","transactionHash":self.env[tx],"logs":[{"address":self.env[addr],"topics":topics,"data":data}]}
    def run_verify(self):
        for name, receipt in self.receipts.items():
            (self.root / (name+".json")).write_text(json.dumps(receipt))
        return verify(self.root,self.env)
    def test_valid(self):
        self.assertEqual(self.run_verify()["value"],"100")
    def test_erc20_directions(self):
        self.env.update(AUTOMATION_KIND="erc20_transfer", TRANSFER_DIRECTION="incoming", WATCHED_USER="0x"+"0"*39+"7", THRESHOLD="100")
        self.receipts["origin"]["logs"][0]["topics"][1:]=[word(8),word(7)]
        self.assertEqual(self.run_verify()["value"],"100")
        self.env["TRANSFER_DIRECTION"]="outgoing"
        with self.assertRaises(ValueError):
            self.run_verify()
        self.receipts["origin"]["logs"][0]["topics"][1:]=[word(7),word(8)]
        self.assertEqual(self.run_verify()["value"],"100")
        self.env["THRESHOLD"]="101"
        with self.assertRaises(ValueError):
            self.run_verify()

    def test_reject_mutations(self):
        cases = [
            ("failed status",lambda r:r["origin"].update(status="0x0")),
            ("wrong transaction",lambda r:r["reactive"].update(transactionHash=word(99))),
            ("wrong emitter",lambda r:r["destination"]["logs"][0].update(address="0x"+"ff"*20)),
            ("wrong topic",lambda r:r["origin"]["logs"][0]["topics"].__setitem__(0,word(99))),
            ("wrong identifier",lambda r:r["reactive"]["logs"][0]["topics"].__setitem__(1,word(99))),
            ("wrong user",lambda r:r["destination"]["logs"][0]["topics"].__setitem__(2,word(99))),
            ("wrong value",lambda r:r["destination"]["logs"][0].update(data=word(101))),
            ("short topics",lambda r:r["reactive"]["logs"][0]["topics"].pop()),
            ("trailing data",lambda r:r["origin"]["logs"][0].update(data=word(100)+word(0)[2:])),
            ("short alert data",lambda r:r["destination"]["logs"][0].update(data=word(100))),
            ("invalid address padding",lambda r:r["origin"]["logs"][0]["topics"].__setitem__(1,word(2**160))),
            ("missing event",lambda r:r["origin"].update(logs=[])),
            ("duplicate event",lambda r:r["reactive"]["logs"].append(copy.deepcopy(r["reactive"]["logs"][0]))),
        ]
        original=copy.deepcopy(self.receipts)
        for label, mutate in cases:
            with self.subTest(label=label):
                self.receipts=copy.deepcopy(original)
                mutate(self.receipts)
                with self.assertRaises(ValueError):
                    self.run_verify()

if __name__ == "__main__":
    unittest.main()
