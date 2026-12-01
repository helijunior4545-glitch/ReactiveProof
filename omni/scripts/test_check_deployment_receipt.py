import unittest
from check_deployment_receipt import check

class DeploymentReceiptTests(unittest.TestCase):
    def test_creation(self):
        tx, signer, address = "0x"+"ab"*32, "0x"+"12"*20, "0x"+"34"*20
        good = dict(status="0x1", transactionHash=tx, **{"from":signer}, contractAddress=address, to=None)
        check(good,tx,signer,address)
        for patch in (dict(status="0x0"),dict(transactionHash="0x"+"cd"*32),{"from":address},dict(contractAddress=signer),dict(to=address),dict(contractAddress=None)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check(dict(good,**patch),tx,signer,address)
