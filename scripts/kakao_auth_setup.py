"""카카오톡 '나에게 보내기' 최초 1회 토큰 발급 및 .env 자동 저장 + 테스트 발송 도우미"""
import json
import os
import re
import webbrowser
from pathlib import Path
import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(ENV_PATH)


def _save_env(updates: dict[str, str]) -> None:
    text = ENV_PATH.read_text(encoding="utf-8") if ENV_PATH.exists() else ""
    for k, v in updates.items():
        if re.search(rf"^{k}=", text, flags=re.M):
            text = re.sub(rf"^{k}=.*$", f"{k}={v}", text, flags=re.M)
        else:
            text += f"\n{k}={v}\n"
    ENV_PATH.write_text(text, encoding="utf-8")


def main():
    rest_key = os.getenv("KAKAO_REST_API_KEY", "").strip()
    if not rest_key:
        rest_key = input("카카오 디벨로퍼스 REST API 키를 입력하세요: ").strip()

    redirect_uri = "https://localhost:3000"
    auth_url = (
        f"https://kauth.kakao.com/oauth/authorize"
        f"?client_id={rest_key}&redirect_uri={redirect_uri}&response_type=code&scope=talk_message"
    )
    print("\n1) 브라우저가 열리면 chois0719@kakao.com 으로 로그인 후 '동의하고 계속하기'를 눌러주세요.")
    print("2) 이동된 페이지 주소창의 `code=...` 뒷부분 값만 복사해 아래에 붙여넣으세요.\n")
    print("인증 URL:", auth_url)
    webbrowser.open(auth_url)

    code = input("\n복사한 code 값을 입력하세요: ").strip()
    if "code=" in code:
        code = code.split("code=")[-1].split("&")[0]

    data = {
        "grant_type": "authorization_code",
        "client_id": rest_key,
        "redirect_uri": redirect_uri,
        "code": code,
    }
    secret = os.getenv("KAKAO_CLIENT_SECRET", "").strip()
    if secret:
        data["client_secret"] = secret

    r = requests.post("https://kauth.kakao.com/oauth/token", data=data, timeout=10)
    res = r.json()
    if "access_token" not in res:
        print("토큰 발급 실패:", res)
        return

    _save_env({
        "KAKAO_REST_API_KEY": rest_key,
        "KAKAO_ACCESS_TOKEN": res["access_token"],
        "KAKAO_REFRESH_TOKEN": res.get("refresh_token", ""),
    })
    print("\n✅ .env 파일에 카카오톡 토큰 자동 저장 완료!")

    # 즉시 테스트 메시지 발송
    test_payload = {
        "object_type": "text",
        "text": "✅ 대표님, 데일리 인텔리전스 카카오톡 연동이 완료되었습니다!\n매일 오전 7시에 핵심 브리핑을 보내드리겠습니다.",
        "link": {"web_url": "https://developers.kakao.com", "mobile_web_url": "https://developers.kakao.com"},
        "button_title": "연동 확인 완료",
    }
    tr = requests.post(
        "https://kapi.kakao.com/v2/api/talk/memo/default/send",
        headers={"Authorization": f"Bearer {res['access_token']}"},
        data={"template_object": json.dumps(test_payload, ensure_ascii=False)},
        timeout=10,
    )
    if tr.status_code == 200:
        print("✅ 카카오톡 '나와의 채팅방'으로 연동 테스트 메시지를 보냈습니다!")
    else:
        print("테스트 발송 응답:", tr.status_code, tr.text)


if __name__ == "__main__":
    main()
