import unittest
from check_creation_input import check

TX="0x"+"11"*32
SIGNER="0x"+"22"*20

class CreationInputTests(unittest.TestCase):
    def setUp(self):
        self.tx={"hash":TX,"from":SIGNER,"to":None,"input":"0x60001234"}

    def run_check(self, tx=None, code="0x6000", args="0x1234"):
        return check("reactor", self.tx if tx is None else tx, TX, SIGNER, code, args)

    def test_exact_creation(self):
        self.assertIn("exact creation input verified",self.run_check())
        self.assertIn("verified",self.run_check(code="0x60001234",args="0x"))

    def test_bytecode_mismatch_diagnostic(self):
        with self.assertRaisesRegex(ValueError,"reactor:.*constructor_suffix_matches=True first_difference_byte=1"):
            self.run_check(code="0x6001")

    def test_constructor_mismatch(self):
        with self.assertRaisesRegex(ValueError,"constructor_suffix_matches=False"):
            self.run_check(args="0x1235")

    def test_missing_input_rejected(self):
        tx=dict(self.tx)
        del tx["input"]
        with self.assertRaisesRegex(ValueError,"RPC input missing"):
            self.run_check(tx)

    def test_wrong_identity_or_noncreation(self):
        for update in ({"hash":"0x0"},{"from":"0x0"},{"to":SIGNER},{"input":"0x6"}):
            with self.subTest(update=update),self.assertRaises(ValueError):
                self.run_check(dict(self.tx,**update))
