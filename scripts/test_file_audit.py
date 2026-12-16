import asyncio
import tempfile
import unittest
from pathlib import Path
from file_audit import synthetic_fixture, select_fixture, inspect_output, compare_output, run_file_workflow, upload_sample, verify_download

class FileAuditTests(unittest.TestCase):
    def test_selection(self):
        for accept, expected in [("image/*","png"),(".jpg","jpeg"),("application/pdf","pdf"),("video/*","mp4"),(".exe",None),("","txt")]:
            with self.subTest(accept=accept):
                self.assertEqual(select_fixture(accept),expected)

    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            for kind in ("png","jpeg","txt","csv","wav"):
                with self.subTest(kind=kind):
                    fixture=synthetic_fixture(kind)
                    path=Path(folder)/fixture["name"]
                    path.write_bytes(fixture["buffer"])
                    self.assertEqual(inspect_output(path,kind)["status"],"PASS")

    def test_corrupt_and_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"sample.png"
            path.write_bytes(b"invalid")
            self.assertEqual(inspect_output(path,"png")["status"],"FAIL")
            path.write_bytes(synthetic_fixture("png")["buffer"])
            self.assertEqual(inspect_output(path,"jpeg")["status"],"FAIL")
            self.assertEqual(inspect_output(path,"png",[1,1])["status"],"FAIL")
            self.assertEqual(compare_output(path,{"kind":"image_pixels","fixture":"png"})["status"],"PASS")

    def test_text_comparison(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"sample.txt"
            path.write_bytes(b"sample")
            self.assertEqual(compare_output(path,{"kind":"text_exact","text":"sample"})["status"],"PASS")
            self.assertEqual(compare_output(path,{"kind":"text_exact","text":"wrong"})["status"],"FAIL")
            self.assertEqual(compare_output(path,None)["status"],"NOT_TESTED")

    def test_no_authorization(self):
        self.assertEqual(asyncio.run(run_file_workflow(None,{},authorized=False))["status"],"BLOCKED")
        self.assertEqual(asyncio.run(upload_sample(None,"input"))["status"],"BLOCKED")
        self.assertEqual(asyncio.run(verify_download(None,"button"))["status"],"BLOCKED")

if __name__ == "__main__":
    unittest.main()
