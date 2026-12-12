# 대표님 전용 데일리 인텔리전스 대시보드

매일 오전 7시, AI·드라마/콘텐츠/IP·유튜브 경쟁/메가/급상승 채널 & 앞광고 광고주 누적 DB·공공 입찰(1억+ 우선)을 자동 수집·요약해 정적 웹 대시보드(`docs/index.html`)로 빌드하고 **카카오톡 + 텔레그램**으로 발송하는 자동화 시스템입니다.

## 빠른 실행 (수동 테스트)
```powershell
python run_daily.py
```
실행 후 `docs/index.html`을 브라우저에서 열면 실시간 수집된 대시보드를 바로 확인할 수 있습니다.

## API 키 연동 (`.env` 설정)
`.env.example`을 복사해 `.env` 파일을 만들고 필요한 키를 채우면 즉시 업그레이드됩니다.
1. **AI 요약 고도화**: `GEMINI_API_KEY` (또는 `ANTHROPIC_API_KEY`) 입력 시 영문 자동 번역 + 3줄 핵심 요약 + 대표님 관점 인사이트 자동 생성
2. **유튜브 정밀 수집**: `YOUTUBE_API_KEY` 입력 시 조회수·유료광고 공식 메타데이터 정밀 수집
3. **나라장터 실시간 1억+ 입찰**: `DATA_GO_KR_API_KEY` (공공데이터포털 조달청 나라장터 입찰공고정보서비스) 입력 시 실시간 용역 입찰 자동 필터링
4. **카카오톡 오전 7시 발송**:
   ```powershell
   python scripts/kakao_auth_setup.py
   ```
   최초 1회 인증 후 발급된 `KAKAO_ACCESS_TOKEN`, `KAKAO_REFRESH_TOKEN`을 `.env`에 넣으면 이후 자동으로 토큰을 갱신하며 발송합니다.
5. **텔레그램 오전 7시 발송**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` 입력

## 매일 오전 7시 자동 실행 설정
- **옵션 A (GitHub Pages + GitHub Actions · 24시간 클라우드 자동화 추천)**:
  1. 이 폴더를 GitHub 저장소로 푸시하고 `Settings → Pages → Source: Deploy from a branch (main / docs)` 활성화
  2. `Settings → Secrets and variables → Actions`에 `.env` 키 등록
  3. `.github/workflows/daily_briefing.yml`이 매일 오전 07:00 KST에 자동 실행·배포·발송합니다.
- **옵션 B (Windows PC 로컬 스케줄러)**:
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1
  ```
