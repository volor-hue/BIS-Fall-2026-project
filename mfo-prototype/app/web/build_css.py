# app/web/build_css.py
# ------------------------------------------------------------
# Builds the site's CSS with Tailwind - no Node.js / npm needed.
#
#   python -m app.web.build_css            build app/web/static/app.css once
#   python -m app.web.build_css --watch    rebuild on every change of a template (Ctrl+C to stop)
#
# The first run downloads the Tailwind "standalone CLI" (one program, ~130 MB) of the version
# config.TAILWIND_VERSION into tools/ (not in git), and checks its SHA-256 against the official
# list of the same release. The built app.css IS in git, so the site works without building;
# rebuild only after you used new classes in a template.
# ------------------------------------------------------------
import argparse
import hashlib
import os
import platform
import subprocess
import sys
import urllib.request

from app.core import config

WEB_DIR = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(WEB_DIR, "styles", "app.css")
OUTPUT = os.path.join(WEB_DIR, "static", "app.css")
RELEASES = "https://github.com/tailwindlabs/tailwindcss/releases/download/v{version}/{name}"


def asset_name():
    """The CLI file name for this computer, as named in the Tailwind release."""
    system = platform.system().lower()
    machine = platform.machine().lower()
    arch = "arm64" if machine in ("arm64", "aarch64") else "x64"
    if system == "windows":
        return f"tailwindcss-windows-{arch}.exe"
    if system == "darwin":
        return f"tailwindcss-macos-{arch}"
    return f"tailwindcss-linux-{arch}"


def cli_path():
    # tools/tailwindcss-v4.1.11-windows-x64.exe: the version is in the name, so a new version
    # in config.TAILWIND_VERSION is downloaded automatically next to the old one.
    name = asset_name().replace("tailwindcss-", f"tailwindcss-v{config.TAILWIND_VERSION}-", 1)
    return os.path.join(config.TOOLS_DIR, name)


def download_cli(path):
    name = asset_name()
    url = RELEASES.format(version=config.TAILWIND_VERSION, name=name)
    print(f"Скачиваю Tailwind CLI v{config.TAILWIND_VERSION} ({name}), ~130 МБ, один раз...")
    os.makedirs(config.TOOLS_DIR, exist_ok=True)
    partial = path + ".part"
    urllib.request.urlretrieve(url, partial)

    sums_url = RELEASES.format(version=config.TAILWIND_VERSION, name="sha256sums.txt")
    with urllib.request.urlopen(sums_url, timeout=60) as response:
        sums = response.read().decode("utf-8")
    expected = next((line.split()[0] for line in sums.splitlines() if line.strip().endswith(name)), None)
    with open(partial, "rb") as handle:
        actual = hashlib.sha256(handle.read()).hexdigest()
    if expected is None or actual != expected:
        os.remove(partial)
        raise SystemExit("Контрольная сумма Tailwind CLI не совпала, файл удалён. Попробуйте ещё раз.")
    os.replace(partial, path)
    if os.name != "nt":
        os.chmod(path, 0o755)
    print("Готово, контрольная сумма совпала.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Собрать CSS сайта (Tailwind).")
    parser.add_argument("--watch", action="store_true", help="пересобирать при каждом изменении шаблонов")
    args = parser.parse_args(argv)

    path = cli_path()
    if not os.path.isfile(path):
        download_cli(path)
    command = [path, "--input", SOURCE, "--output", OUTPUT, "--minify"]
    if args.watch:
        command.append("--watch")
    print("Сборка: app/web/styles/app.css -> app/web/static/app.css")
    try:
        return subprocess.call(command, cwd=WEB_DIR)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
