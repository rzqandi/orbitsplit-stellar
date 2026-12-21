import unittest

from orbitsplit import (Recipient, build_invoice, is_valid_stellar_address,
                        sep7_pay_uri, split_amount, stroops_to_xlm, xlm_to_stroops)

A = "GA5ZSEJYB37JRC5AVCIA5MOP4RHTM335X2KGX3IHOJAPP5RE34K4KZVN"
B = "GCEZWKCA5VLDNRLN3RPRJMRZOX3Z6G5CHCGSNFHEYVXM3XOJMDS674JZ"
C = "GANGVE4FKZC3QWKQZ2SDNCVVKW323ZWEPCDZN32MQRTQW3ZHWCO5MQEH"


class AddressTests(unittest.TestCase):
    def test_valid(self):
        for addr in (A, B, C):
            self.assertTrue(is_valid_stellar_address(addr), addr)

    def test_corrupted_checksum_rejected(self):
        bad = A[:-1] + ("A" if A[-1] != "A" else "B")
        self.assertFalse(is_valid_stellar_address(bad))

    def test_garbage_rejected(self):
        for bad in ("", "G123", A.lower(), None, 42, "S" + A[1:]):
            self.assertFalse(is_valid_stellar_address(bad))


class MoneyTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(xlm_to_stroops("1"), 10_000_000)
        self.assertEqual(xlm_to_stroops("0.0000001"), 1)
        self.assertEqual(xlm_to_stroops("12.5"), 125_000_000)

    def test_reject(self):
        for bad in ("0", "-1", "0.00000001", "abc", ""):
            with self.assertRaises(ValueError):
                xlm_to_stroops(bad)

    def test_format_roundtrip(self):
        for s in ("1", "0.0000001", "12.5", "1000000.1234567"):
            self.assertEqual(stroops_to_xlm(xlm_to_stroops(s)), s)


class SplitTests(unittest.TestCase):
    def test_weighted_exact(self):
        shares = split_amount("100", [Recipient(A, 2), Recipient(B, 1), Recipient(C, 1)])
        self.assertEqual([s.xlm for s in shares], ["50", "25", "25"])

    def test_sum_invariant_awkward(self):
        # 1 XLM split 3 ways cannot divide evenly in stroops; sum must hold.
        shares = split_amount("1", [Recipient(A), Recipient(B), Recipient(C)])
        self.assertEqual(sum(s.stroops for s in shares), 10_000_000)
        self.assertEqual(sorted(s.stroops for s in shares),
                         [3_333_333, 3_333_333, 3_333_334])

    def test_single_stroop_each(self):
        shares = split_amount("0.0000003", [Recipient(A), Recipient(B), Recipient(C)])
        self.assertEqual([s.stroops for s in shares], [1, 1, 1])

    def test_rejections(self):
        with self.assertRaises(ValueError):
            split_amount("10", [])
        with self.assertRaises(ValueError):
            split_amount("10", [Recipient(A), Recipient(A)])
        with self.assertRaises(ValueError):
            split_amount("0.0000002", [Recipient(A), Recipient(B), Recipient(C)])
        with self.assertRaises(ValueError):
            Recipient("not-an-address")
        with self.assertRaises(ValueError):
            Recipient(A, 0)


class InvoiceTests(unittest.TestCase):
    def test_deterministic_id(self):
        r = [Recipient(A, 1, "a"), Recipient(B, 3, "b")]
        self.assertEqual(build_invoice("10", r, "t")["invoice_id"],
                         build_invoice("10", r, "t")["invoice_id"])
        self.assertNotEqual(build_invoice("10", r, "t")["invoice_id"],
                            build_invoice("11", r, "t")["invoice_id"])

    def test_sep7_uri(self):
        share = split_amount("10", [Recipient(A)])[0]
        uri = sep7_pay_uri(share, memo="rent split", message="June")
        self.assertTrue(uri.startswith(f"stellar:pay?destination={A}&amount=10"))
        self.assertIn("memo=rent%20split", uri)
        with self.assertRaises(ValueError):
            sep7_pay_uri(share, memo="x" * 29)


if __name__ == "__main__":
    unittest.main()
