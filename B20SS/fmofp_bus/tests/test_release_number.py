"""The release number is written twice, for the C++ programs and for the Python package: they agree."""
import os
import re
import unittest

B20SS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def found(path, pattern):
    with open(os.path.join(B20SS, path), encoding="utf-8") as source:
        return re.search(pattern, source.read(), re.M).group(1)


class ReleaseNumberTest(unittest.TestCase):
    def test_the_programs_the_package_and_the_manual_say_the_same(self):
        release = found("FMOFP/__init__.py", r'^__version__ = "([\d.]+)"')
        self.assertEqual(release, found("ofp/CMakeLists.txt", r"^\s+VERSION (\d+\.\d+\.\d+)"))
        self.assertEqual(release, found("FMOFP_User_Manual/00_Title_and_TOC.md", r"FMOFP (\d+\.\d+\.\d+),"))


if __name__ == "__main__":
    unittest.main()
