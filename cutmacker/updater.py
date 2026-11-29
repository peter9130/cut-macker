"""Silent update check and user-approved download/install.

The network and installation layer is intentionally dependency-free:
GitHub's Releases API + urllib.  All downloads are verified against the
release's SHA256SUMS.txt before anything is installed.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QObject, pyqtSignal

from . import __version__

REPO = "peter9130/cut-macker"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
USER_AGENT = f"Cut-Macker-Updater/{__version__}"


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    tag: str
    title: str
    notes: str
    asset_name: str
    asset_url: str
    asset_size: int
    checksum_url: str | None
    page_url: str


def version_tuple(value: str) -> tuple[int, ...]:
    value = str(value).strip().lower().lstrip("v")
    parts = re.findall(r"\d+", value)
    return tuple(int(p) for p in parts[:4]) if parts else ()


def is_newer(latest: str, current: str) -> bool:
    a, b = version_tuple(latest), version_tuple(current)
    size = max(len(a), len(b))
    return a + (0,) * (size - len(a)) > b + (0,) * (size - len(b))


def _arch() -> str:
    machine = platform.machine().lower()
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("x86_64", "amd64", "i386", "i686"):
        return "x86_64"
    return machine


def select_asset(assets: list[dict], system: str | None = None, machine: str | None = None) -> dict | None:
    system = system or sys.platform
    arch = machine or _arch()
    names = [(a.get("name", ""), a) for a in assets]
    wanted: list[str] = []
    if system == "darwin":
        arch_tag = "arm64" if arch == "arm64" else "x86_64"
        wanted = [f"macOS-{arch_tag}.zip", f"macOS-{arch_tag}.dmg"]
    elif system.startswith("win"):
        wanted = ["Windows-x64-Setup.exe", "Windows-x64.zip"]
    elif system.startswith("linux"):
        arch_tag = "x86_64" if arch == "x86_64" else ("aarch64" if arch == "arm64" else arch)
        wanted = [f"Linux-{arch_tag}.tar.gz", "Linux-x86_64.tar.gz"]
    for suffix in wanted:
        for name, asset in names:
            if name.endswith(suffix):
                return asset
    return None


def checksum_for(text: str, filename: str) -> str | None:
    target = Path(filename).name
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        digest, name = parts[0], parts[1].lstrip("./")
        if Path(name).name == target and re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            return digest.lower()
    return None


def _http_get_bytes(url: str, timeout: int = 20, accept: str = "*/*") -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": accept},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.read()
    except Exception as first_error:
        # Some Python installs (notably python.org macOS builds without a
        # certificate bundle) cannot verify GitHub's certificate.  curl uses
        # the system trust store, which is available on macOS/Windows/Linux.
        curl = shutil.which("curl") or ("/usr/bin/curl" if sys.platform == "darwin" else None)
        if not curl:
            raise first_error
        try:
            result = subprocess.run(
                [curl, "-fsSL", "--max-time", str(max(20, timeout)), "-A", USER_AGENT,
                 "-H", f"Accept: {accept}", url],
                capture_output=True,
                check=True,
            )
            return result.stdout
        except Exception:
            raise first_error


def _request_json(url: str) -> dict:
    return json.loads(_http_get_bytes(url, 15, "application/vnd.github+json").decode("utf-8"))


def find_update(current: str = __version__, system: str | None = None, machine: str | None = None) -> UpdateInfo | None:
    data = _request_json(API_URL)
    tag = str(data.get("tag_name", "")).strip()
    if not tag or not is_newer(tag, current):
        return None
    asset = select_asset(data.get("assets", []), system, machine)
    if asset is None:
        return None
    checksum_url = None
    for item in data.get("assets", []):
        if item.get("name") == "SHA256SUMS.txt":
            checksum_url = item.get("browser_download_url")
            break
    return UpdateInfo(
        version=tag.lstrip("vV"),
        tag=tag,
        title=str(data.get("name") or f"Cut-Macker {tag}"),
        notes=str(data.get("body") or ""),
        asset_name=str(asset.get("name", "")),
        asset_url=str(asset.get("browser_download_url", "")),
        asset_size=int(asset.get("size", 0)),
        checksum_url=checksum_url,
        page_url=str(data.get("html_url", f"https://github.com/{REPO}/releases/tag/{tag}")),
    )


def _checksum_text(info: UpdateInfo) -> str:
    if not info.checksum_url:
        raise RuntimeError("发布页缺少 SHA256SUMS.txt，已停止自动安装")
    return _http_get_bytes(info.checksum_url, 20).decode("utf-8", errors="replace")


def download_update(
    info: UpdateInfo,
    progress: Callable[[int, int], None] | None = None,
    cancel: threading.Event | None = None,
) -> tuple[Path, str]:
    if not info.asset_url:
        raise RuntimeError("没有可下载的更新资产")
    expected = checksum_for(_checksum_text(info), info.asset_name)
    if expected is None:
        raise RuntimeError("校验文件中找不到当前安装包，已停止安装")
    target_dir = Path(tempfile.mkdtemp(prefix="cutmacker-update-"))
    target = target_dir / (info.asset_name or "update.bin")
    total = max(0, int(info.asset_size))
    digest = hashlib.sha256()
    downloaded = 0
    try:
        req = urllib.request.Request(info.asset_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as response, target.open("wb") as fh:
            total = int(response.headers.get("Content-Length") or total or 0)
            while True:
                if cancel is not None and cancel.is_set():
                    raise RuntimeError("下载已取消")
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                if progress is not None:
                    progress(downloaded, total)
    except Exception as first_error:
        if cancel is not None and cancel.is_set():
            target.unlink(missing_ok=True)
            raise RuntimeError("下载已取消")
        # urllib was unable to complete/trust the transfer; retry with curl.
        curl = shutil.which("curl") or ("/usr/bin/curl" if sys.platform == "darwin" else None)
        if not curl:
            target.unlink(missing_ok=True)
            raise first_error
        target.unlink(missing_ok=True)
        digest = hashlib.sha256()
        try:
            proc = subprocess.Popen(
                [curl, "-fL", "--connect-timeout", "20", "--max-time", "1800",
                 "-A", USER_AGENT, "-o", str(target), info.asset_url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            raise first_error
        while proc.poll() is None:
            if cancel is not None and cancel.is_set():
                proc.terminate()
                target.unlink(missing_ok=True)
                raise RuntimeError("下载已取消")
            try:
                downloaded = target.stat().st_size
            except OSError:
                downloaded = 0
            if progress is not None:
                progress(downloaded, total)
            time.sleep(0.2)
        if proc.returncode != 0 or not target.exists():
            target.unlink(missing_ok=True)
            raise first_error
        with target.open("rb") as fh:
            while True:
                chunk = fh.read(256 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
            downloaded = target.stat().st_size
            if progress is not None:
                progress(downloaded, total or downloaded)
    if digest.hexdigest().lower() != expected:
        target.unlink(missing_ok=True)
        raise RuntimeError("更新包 SHA-256 校验失败，已停止安装")
    return target, expected


def _find_app_bundle() -> Path | None:
    exe = Path(sys.executable).resolve()
    for parent in [exe, *exe.parents]:
        if parent.suffix == ".app":
            return parent
    return None


def _open_folder(path: Path) -> None:
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        elif sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def _spawn_detached(script: Path, *args: str) -> None:
    subprocess.Popen(
        ["/bin/bash" if sys.platform == "darwin" else "/bin/sh", str(script), *args],
        start_new_session=True,
        close_fds=True,
    )


def _install_macos(archive: Path, info: UpdateInfo) -> tuple[bool, str]:
    app = _find_app_bundle()
    if app is None or not getattr(sys, "frozen", False):
        _open_folder(archive.parent)
        return False, "当前为源码运行模式，更新包已下载到文件夹"
    extract = Path(tempfile.mkdtemp(prefix="cutmacker-update-unpack-"))
    try:
        subprocess.run(["ditto", "-x", "-k", str(archive), str(extract)], check=True, capture_output=True)
    except Exception as exc:
        return False, f"解压更新包失败：{exc}"
    candidates = list(extract.rglob("Cut-Macker.app"))
    if not candidates:
        return False, "更新包中没有找到 Cut-Macker.app"
    new_app = candidates[0]
    script = extract / "install.sh"
    script.write_text(
        "#!/bin/bash\n"
        "set -u\n"
        "pid=\"$1\"; src=\"$2\"; dst=\"$3\"\n"
        "while kill -0 \"$pid\" 2>/dev/null; do sleep 0.4; done\n"
        "backup=\"${dst}.update-backup\"\n"
        "rm -rf \"$backup\" 2>/dev/null || true\n"
        "if mv \"$dst\" \"$backup\" 2>/dev/null && /usr/bin/ditto \"$src\" \"$dst\" 2>/dev/null; then\n"
        "  /usr/bin/xattr -dr com.apple.quarantine \"$dst\" 2>/dev/null || true\n"
        "  rm -rf \"$backup\" 2>/dev/null || true\n"
        "  open -n \"$dst\"\n"
        "  exit 0\n"
        "fi\n"
        "[ -d \"$backup\" ] && [ ! -d \"$dst\" ] && mv \"$backup\" \"$dst\" 2>/dev/null || true\n"
        "alt=\"$HOME/Applications/Cut-Macker.app\"\n"
        "mkdir -p \"$HOME/Applications\"\n"
        "rm -rf \"$alt\"\n"
        "/usr/bin/ditto \"$src\" \"$alt\" || exit 1\n"
        "/usr/bin/xattr -dr com.apple.quarantine \"$alt\" 2>/dev/null || true\n"
        "open -n \"$alt\"\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    try:
        _spawn_detached(script, str(os.getpid()), str(new_app), str(app))
    except Exception as exc:
        return False, f"启动更新助手失败：{exc}"
    return True, "正在安装更新，应用将重启"


def _install_windows(archive: Path, info: UpdateInfo) -> tuple[bool, str]:
    if archive.suffix.lower() == ".exe":
        try:
            subprocess.Popen(
                [str(archive), "/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS", "/NORESTART"],
                close_fds=True,
            )
            return True, "正在启动安装程序，应用将退出"
        except Exception as exc:
            return False, f"启动安装程序失败：{exc}"
    _open_folder(archive.parent)
    return False, "更新包已下载，请手动运行安装程序"


def _install_linux(archive: Path, info: UpdateInfo) -> tuple[bool, str]:
    if not getattr(sys, "frozen", False):
        _open_folder(archive.parent)
        return False, "当前为源码运行模式，更新包已下载到文件夹"
    bundle = Path(sys.executable).resolve().parent
    unpack = Path(tempfile.mkdtemp(prefix="cutmacker-update-unpack-"))
    try:
        with tarfile.open(archive, "r:gz") as tf:
            members = [m for m in tf.getmembers() if not m.name.startswith("/") and ".." not in Path(m.name).parts]
            tf.extractall(unpack, members=members)
    except Exception as exc:
        return False, f"解压更新包失败：{exc}"
    candidates = [p for p in unpack.rglob("Cut-Macker") if p.is_dir() and (p / "Cut-Macker").exists()]
    if not candidates:
        return False, "更新包中没有找到 Cut-Macker 运行目录"
    new_bundle = candidates[0]
    helper = unpack / "install.sh"
    helper.write_text(
        "#!/bin/sh\n"
        "set -u\n"
        "pid=\"$1\"; src=\"$2\"; dst=\"$3\"\n"
        "while kill -0 \"$pid\" 2>/dev/null; do sleep 0.4; done\n"
        "backup=\"${dst}.update-backup\"\n"
        "rm -rf \"$backup\" 2>/dev/null || true\n"
        "if mv \"$dst\" \"$backup\" 2>/dev/null && cp -a \"$src\" \"$dst\" 2>/dev/null; then\n"
        "  rm -rf \"$backup\" 2>/dev/null || true\n"
        "  nohup \"$dst/Cut-Macker\" >/dev/null 2>&1 &\n"
        "  exit 0\n"
        "fi\n"
        "[ -d \"$backup\" ] && [ ! -d \"$dst\" ] && mv \"$backup\" \"$dst\" 2>/dev/null || true\n"
        "alt=\"$HOME/.local/share/Cut-Macker\"\n"
        "mkdir -p \"$HOME/.local/share\"\n"
        "rm -rf \"$alt\"\n"
        "cp -a \"$src\" \"$alt\" || exit 1\n"
        "nohup \"$alt/Cut-Macker\" >/dev/null 2>&1 &\n",
        encoding="utf-8",
    )
    helper.chmod(0o755)
    try:
        _spawn_detached(helper, str(os.getpid()), str(new_bundle), str(bundle))
    except Exception as exc:
        return False, f"启动更新助手失败：{exc}"
    return True, "正在安装更新，应用将重启"


def install_update(archive: Path, info: UpdateInfo) -> tuple[bool, str]:
    if sys.platform == "darwin":
        return _install_macos(archive, info)
    if sys.platform.startswith("win"):
        return _install_windows(archive, info)
    if sys.platform.startswith("linux"):
        return _install_linux(archive, info)
    _open_folder(archive.parent)
    return False, "当前平台不支持自动安装，更新包已下载"


class UpdateManager(QObject):
    update_available = pyqtSignal(object)
    check_complete = pyqtSignal(object)
    check_failed = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    download_ready = pyqtSignal(object)
    download_failed = pyqtSignal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._checking = False
        self._downloading = False
        self._cancel = threading.Event()

    def check(self, silent: bool = True) -> None:
        if self._checking:
            return
        self._checking = True

        def worker():
            try:
                info = find_update()
            except Exception as exc:
                self._checking = False
                if not silent:
                    self.check_failed.emit(str(exc))
                else:
                    self.check_complete.emit(None)
                return
            self._checking = False
            self.check_complete.emit(info)
            if info is not None:
                self.update_available.emit(info)

        threading.Thread(target=worker, daemon=True).start()

    def download(self, info: UpdateInfo) -> None:
        if self._downloading:
            return
        self._downloading = True
        self._cancel.clear()

        def worker():
            try:
                archive, _digest = download_update(
                    info,
                    progress=lambda done, total: self.progress.emit(done, total),
                    cancel=self._cancel,
                )
            except Exception as exc:
                self._downloading = False
                self.download_failed.emit(str(exc))
                return
            self._downloading = False
            self.download_ready.emit((archive, info))

        threading.Thread(target=worker, daemon=True).start()

    def cancel_download(self) -> None:
        self._cancel.set()
