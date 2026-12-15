from unittest import TestCase
from src.script import parse


class ScriptTests(TestCase):
    def test_unicode_and_relationships(self):
        script = '\ufeffPage 1\n## skip\n"": It’s “A”...\nand B!\n\n//: …\n//: Yes.\nPage 2\nST: Hey!'
        pages = parse(script)
        self.assertEqual(pages[1][0].text, "It’s “A”...\nand B!")
        self.assertEqual([x.previous for x in pages[1]], [None, 1, 2])
        self.assertEqual(pages[2][0].index, 1)
        self.assertEqual(pages[2][0].prefix, "PH:")

    def test_markers(self):
        for markers in [
            ['"":', "():", "::", "[]:", "ST:", "OT:"],
            ["B:", "P:", "I:", "C:", "PH:", "HB:"],
        ]:
            entries = parse("\n".join(f"{m} Hello" for m in markers))[1]
            self.assertEqual(
                [e.prefix for e in entries], ["B:", "P:", "I:", "C:", "PH:", "HB:"]
            )
            self.assertEqual([e.text for e in entries], ["Hello"] * 6)
        self.assertEqual(parse(":: hello\n//: there")[1][1].prefix, "I:")

    def test_invalid(self):
        for source in [
            "## only",
            "//: hi",
            "B:\nP: hi",
            "B: a\nZZ: b",
            "Page 2\nPage 1",
            "Page 0",
            "B: a\nPage 2\n//: b",
        ]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                parse(source)

    def test_word_chapter(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from zipfile import ZipFile
        from src.script import read_script

        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "chapter.docx"
            with ZipFile(p, "w") as z:
                z.writestr(
                    "word/document.xml",
                    """<w:document xmlns:w="urn:word"><w:body>
                  <w:p><w:r><w:t>===P1 dn</w:t></w:r></w:p>
                  <w:p><w:r><w:t>$$: Rock </w:t></w:r><w:r><w:t>&amp; roll…</w:t></w:r></w:p>
                  <w:p><w:r><w:t>===P2</w:t></w:r></w:p>
                  <w:p><w:r><w:t>[title]</w:t></w:r></w:p>
                  <w:p><w:r><w:t>CT: Heading</w:t></w:r></w:p>
                  <w:p><w:r><w:t>SFX: Tap</w:t></w:r></w:p>
                  </w:body></w:document>""",
                )
            pages = parse(read_script(p))
            self.assertEqual(pages[1][0].text, "Rock & roll…")
            self.assertEqual([e.kind for e in pages[2]], ["title", "effect"])
