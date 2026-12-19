import json
from pathlib import Path
import tempfile
from unittest import TestCase, skipUnless
import importlib.util
from unittest.mock import Mock
from src.delivery import deliver
from src.assets import digest
from src.workflow import prepare
from tests.test_native import style


class Packaging(TestCase):
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "qa.json").write_text('{"status":"review"}')
            with self.assertRaises(ValueError):
                deliver(p, p / "out")

    def test_font_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            profile = p / "profile.json"
            profile.write_text(json.dumps({"styles": [style()]}))
            script = p / "translation.txt"
            script.write_text("B: Hello.\nSFX: Boom!")
            registry = p / "index.json"
            registry.write_text("{}")
            with self.assertRaisesRegex(ValueError, "Missing fonts.*NanumGothic"):
                prepare(profile, script, registry, p / "one")
            face = p / "test.ttf"
            face.write_bytes(b"nonfont test data")
            registry.write_text(json.dumps({"NanumGothic": {digest(face): str(face)}}))
            self.assertEqual(
                prepare(profile, script, registry, p / "two"), ["NanumGothic"]
            )


@skipUnless(
    importlib.util.find_spec("discord") and importlib.util.find_spec("requests"),
    "optional Discord dependencies",
)
class GatewayTests(TestCase):
    def test_command_and_private_inputs(self):
        from src.discord_bot import build, check_inputs, discord
        from src.cloud_io import public_ref

        a, tree = build({"DISCORD_GUILD": "111", "DISCORD_OWNER": "222"})
        commands = tree.get_commands(guild=discord.Object(id=111))
        self.assertEqual([x.name for x in commands], ["typeset", "status"])
        self.assertFalse(a.intents.message_content)
        for url in [
            "https://drive.google.com:123/file/d/1234567890",
            "http://drive.google.com/file/d/1234567890",
            "https://drive.google.com.example.com/open?id=abcdef123456789",
        ]:
            with self.assertRaises(ValueError):
                public_ref(url)
        for url, kind in [
            ("docs.google.com/document/d/abcdefghijk/edit", "doc"),
            ("drive.google.com/drive/folders/abcdefghijk", "folder"),
            ("drive.google.com/file/d/abcdefghijk/view", "file"),
        ]:
            self.assertEqual(public_ref("https://" + url), (kind, "abcdefghijk"))
        for link, file in [(None, None), ("link", True)]:
            with self.assertRaises(ValueError):
                check_inputs(link, file)

    def test_resumable_and_verify(self):
        from src.cloud_io import upload

        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "chapter.7z"
            file.write_bytes(b"1" * (9 << 20))
            http = Mock()
            http.post.return_value.headers = {
                "Location": "https://www.googleapis.com/upload/unit-test"
            }
            first = Mock(status_code=308, headers={"Range": "bytes=0-8388607"})
            second = Mock(status_code=200)
            second.json.return_value = {"id": "file"}
            http.put.side_effect = [first, second]
            http.get.return_value.json.return_value = {
                "webViewLink": "private",
                "size": 9 << 20,
                "sha256Checksum": digest(file),
                "name": file.name,
                "parents": ["folder"],
                "shared": False,
            }
            self.assertEqual(upload(http, file, "folder"), "private")
            self.assertEqual(http.put.call_count, 2)
            self.assertEqual(
                http.put.call_args.kwargs["headers"]["Content-Range"],
                "bytes 8388608-9437183/9437184",
            )
