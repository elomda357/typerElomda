"""Optional private guild gateway. Native work runs in a clean subprocess."""

import asyncio
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
from uuid import uuid4
import discord
from discord import app_commands
from .cloud_io import download, publish, session
from .workflow import ROOT


def settings():
    names = [
        "DISCORD_TOKEN",
        "DISCORD_GUILD",
        "DISCORD_OWNER",
        "DRIVE_PUBLIC_KEY",
        "DRIVE_TOKEN",
        "TYPER_FONT_INDEX",
    ]
    missing = [k for k in names if not os.getenv(k)]
    if missing:
        raise SystemExit("Configure " + ", ".join(missing))
    return {name: os.environ[name] for name in names}


def check_inputs(link, file):
    if bool(link) == bool(file):
        raise ValueError("Choose one translation link or attachment")


async def save(item, target, allowed, limit):
    ext = Path(item.filename).suffix.lower()
    if ext not in allowed or not 0 < item.size <= limit:
        raise ValueError("Invalid attachment type or size")
    path = target.with_suffix(ext)
    await asyncio.wait_for(item.save(path), timeout=90)
    if path.stat().st_size != item.size:
        raise ValueError("Incomplete attachment")
    return path


async def worker(cmd, log):
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        in {"PATH", "LANG", "LC_ALL", "HOME", "TMPDIR", "TYPER_7Z", "LD_LIBRARY_PATH"}
    }
    with log.open("xb") as f:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=f, stderr=f, env=env, cwd=ROOT, start_new_session=True
        )
        try:
            status = await asyncio.wait_for(proc.wait(), timeout=2400)
        except (asyncio.CancelledError, asyncio.TimeoutError):
            if proc.returncode is None:
                os.killpg(proc.pid, signal.SIGINT)
                try:
                    await asyncio.wait_for(proc.wait(), timeout=15)
                except asyncio.TimeoutError:
                    os.killpg(proc.pid, signal.SIGKILL)
                    await proc.wait()
            raise
    if status not in (0, 3):
        for line in reversed(log.read_text(errors="replace").splitlines()):
            if line.startswith(
                (
                    "ValueError: Missing fonts",
                    "ValueError: Conflicting font",
                    "ValueError: Expected one preset",
                )
            ):
                raise ValueError(line[12:400])
        raise RuntimeError("Failed native job")


def build(config):
    guild = discord.Object(id=int(config["DISCORD_GUILD"]))
    owner = int(config["DISCORD_OWNER"])
    base = Path(os.getenv("TYPER_JOBS", str(ROOT / "private" / "bot-jobs"))).resolve()
    gate = asyncio.Lock()
    pending = set()

    class Bot(discord.Client):
        async def setup_hook(self):
            await tree.sync(guild=guild)

    app = Bot(
        intents=discord.Intents.none(), allowed_mentions=discord.AllowedMentions.none()
    )
    tree = app_commands.CommandTree(app)

    @tree.command(
        name="typeset",
        description="Edit a chapter privately in TypeR Studio",
        guild=guild,
    )
    @app_commands.describe(
        raw="Public Drive ZIP or folder of pages",
        profile="TypeR style JSON",
        translation_link="Public Google Docs or Drive TXT/DOCX",
        translation_file="TXT or DOCX instead of a link",
        fonts="Optional missing TTF, OTF, TTC or ZIP of fonts",
    )
    async def typeset(
        interaction: discord.Interaction,
        raw: str,
        profile: discord.Attachment,
        translation_link: str | None = None,
        translation_file: discord.Attachment | None = None,
        fonts: discord.Attachment | None = None,
    ):
        if interaction.guild_id != guild.id or interaction.user.id != owner:
            return await interaction.response.send_message(
                "Private command.", ephemeral=True
            )
        if len(pending) >= 3:
            return await interaction.response.send_message(
                "Queue full. Try again later.", ephemeral=True
            )
        job = uuid4().hex[:12]
        pending.add(job)

        async def notify(message):
            try:
                await interaction.edit_original_response(content=f"{job} · {message}")
            except discord.HTTPException:
                pass  # /status survives webhook expiry

        try:
            await interaction.response.defer(ephemeral=True, thinking=True)
            check_inputs(translation_link, translation_file)
            base.mkdir(mode=0o700, parents=True, exist_ok=True)

            def state(message):
                target = base / (job + ".txt")
                part = target.with_suffix(".tmp")
                part.write_text(message)
                part.replace(target)

            state("Queued")
            await notify("Queued. Use /status with this ID for long jobs.")
            # Attachments have expiring URLs. Download before waiting for Studio.
            with tempfile.TemporaryDirectory(dir=base) as temp:
                folder = Path(temp)
                preset = await save(profile, folder / "profile", {".json"}, 16 << 20)
                script = (
                    await save(
                        translation_file,
                        folder / "translation",
                        {".txt", ".docx"},
                        16 << 20,
                    )
                    if translation_file
                    else None
                )
                extra = (
                    await save(
                        fonts,
                        folder / "extra",
                        {".ttf", ".otf", ".ttc", ".zip"},
                        64 << 20,
                    )
                    if fonts
                    else None
                )
                async with gate:
                    state("Downloading public inputs")
                    await notify("Downloading public inputs")
                    chapter = await asyncio.to_thread(download, raw, folder / "raw")
                    if script is None:
                        script = await asyncio.to_thread(
                            download, translation_link, folder / "translation", True
                        )
                    work = base / job
                    cmd = [
                        sys.executable,
                        "-m",
                        "src.workflow",
                        "--index",
                        str(Path(config["TYPER_FONT_INDEX"]).resolve()),
                        "--raw",
                        str(chapter),
                        "--translation",
                        str(script),
                        "--profile",
                        str(preset),
                        "--work",
                        str(work),
                    ]
                    if extra:
                        cmd += ["--extra", str(extra)]
                    if os.getenv("TYPER_STYLE_IDS"):
                        cmd += ["--ids", *os.environ["TYPER_STYLE_IDS"].split()]
                    state("TypeR running")
                    await notify("TypeR running")
                    await worker(cmd, base / (job + ".log"))
                    output = work / "delivery"
                    report = json.loads((output / "manifest.json").read_text())
                    state("Verifying private Drive delivery")
                    await notify("Verifying private Drive delivery")
                    with session(Path(config["DRIVE_TOKEN"])) as http:
                        url = await asyncio.to_thread(
                            publish, http, output, "TypeR - " + job
                        )
                    message = f"{report['status']} · {report['pages']} pages · {url}"
                    if report.get("archive_error"):
                        message += " · 7z unavailable"
                    state(message)
                    await notify(message)
        except Exception as exc:
            message = f"Error · {type(exc).__name__}. Check private job logs."
            if type(exc) is ValueError:
                message = discord.utils.escape_mentions(str(exc)[:400])
            if base.is_dir():
                (base / (job + ".txt")).write_text(message)
            await notify(message)
        finally:
            pending.discard(job)

    @tree.command(
        name="status", description="Read a private chapter job status", guild=guild
    )
    async def status(interaction: discord.Interaction, job: str):
        if (
            interaction.guild_id != guild.id
            or interaction.user.id != owner
            or len(job) != 12
            or any(c not in "abcdef0123456789" for c in job)
        ):
            return await interaction.response.send_message(
                "Unavailable.", ephemeral=True
            )
        path = base / (job + ".txt")
        await interaction.response.send_message(
            path.read_text() if path.is_file() else "Unknown ID", ephemeral=True
        )

    return app, tree


if __name__ == "__main__":
    os.umask(0o077)
    config = settings()
    bot, _ = build(config)
    bot.run(config["DISCORD_TOKEN"])
