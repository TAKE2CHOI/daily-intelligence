"""대시보드 내부 '지금 업데이트' 버튼과 연동되는 경량 로컬 업데이트 서버 (127.0.0.1:8765)"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PYTHON_EXE = sys.executable

STATE = {
    "running": False,
    "status": "idle",
    "message": "대기 중",
    "started_at": None,
    "finished_at": None,
}
LOCK = threading.Lock()


def _run_pipeline_bg(mode: str = "full") -> None:
    try:
        cmd = [PYTHON_EXE, str(BASE_DIR / "run_daily.py"), "--no-send"]
        if mode == "ratings":
            cmd = [PYTHON_EXE, str(BASE_DIR / "run_daily.py"), "--ratings-only"]
        res = subprocess.run(
            cmd,
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
        )
        with LOCK:
            STATE["running"] = False
            STATE["finished_at"] = time.strftime("%H:%M:%S")
            if res.returncode == 0:
                STATE["status"] = "done"
                STATE["message"] = "업데이트 및 웹 배포 완료!"
            else:
                STATE["status"] = "error"
                STATE["message"] = f"오류 발생: {(res.stderr or res.stdout)[-120:]}"
    except Exception as exc:
        with LOCK:
            STATE["running"] = False
            STATE["status"] = "error"
            STATE["message"] = f"실행 예외: {exc}"


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/api/status"):
            with LOCK:
                self._send_json(200, dict(STATE))
        else:
            self._send_json(200, {"ok": True, "service": "daily-intelligence-updater"})

    def do_POST(self):
        if self.path.startswith("/api/update"):
            mode = "ratings" if "mode=ratings" in self.path else "full"
            with LOCK:
                if STATE["running"]:
                    self._send_json(200, {"started": False, **STATE})
                    return
                STATE["running"] = True
                STATE["status"] = "running"
                STATE["message"] = "최신 뉴스·시청률·유튜브·입찰 수집 및 AI 요약 중..."
                STATE["started_at"] = time.strftime("%H:%M:%S")
                STATE["finished_at"] = None
            threading.Thread(target=_run_pipeline_bg, args=(mode,), daemon=True).start()
            self._send_json(200, {"started": True, **STATE})
        else:
            self._send_json(404, {"error": "not found"})

    def log_message(self, format, *args):
        return


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
