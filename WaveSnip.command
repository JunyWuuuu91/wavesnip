#!/bin/zsh
cd -- "${0:A:h}" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3 >/dev/null; then
    echo '请安装 Python 3.9 或更高版本，或直接打开 index.html 导出 WAV。'
    exit 1
fi
exec python3 -I -B studio.py --open
