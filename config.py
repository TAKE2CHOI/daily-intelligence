"""대표님 전용 데일리 인텔리전스 대시보드 설정 파일 (v2)"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ARCHIVE_DIR = DATA_DIR / "archive"
DOCS_DIR = BASE_DIR / "docs"
DOCS_DATA_DIR = DOCS_DIR / "data"
ADVERTISER_DB_PATH = DATA_DIR / "advertisers_db.json"

for d in (DATA_DIR, ARCHIVE_DIR, DOCS_DIR, DOCS_DATA_DIR):
    d.mkdir(parents=True, exist_ok=True)

# 신뢰도 높은 주요 언론·전문 매체 화이트리스트
TRUSTED_MEDIA_DOMAINS = [
    "aitimes.com", "etnews.com", "bloter.net", "zdnet.co.kr", "platum.kr",
    "techm.kr", "mk.co.kr", "hankyung.com", "chosun.com", "joongang.co.kr",
    "donga.com", "yna.co.kr", "newsis.com", "edaily.co.kr", "sedaily.com",
    "mediatoday.co.kr", "madtimes.org", "brandbrief.co.kr", "i-boss.co.kr",
    "openads.co.kr", "techcrunch.com", "variety.com", "theverge.com",
    "hollywoodreporter.com", "tubefilter.com"
]

# 오늘의 주요 브리핑 4대 카테고리
# 1. 드라마  2. AI  3. YOUTUBE  4. 기타(문화·복합 + 서울랜드 필수)
NEWS_QUERIES = [
    {
        "group": "drama",
        "cat": "드라마",
        "media": "언론기사",
        "query": '(드라마 제작 OR OTT 오리지널 OR 콘텐츠 IP OR 웹드라마 OR 방송 편성) when:3d',
        "limit": 4,
    },
    {
        "group": "ai",
        "cat": "AI",
        "media": "언론기사",
        "query": '(생성형 AI 영상 제작 OR AI 콘텐츠 OR AI 에이전트 OR Runway OR Sora OR Veo) when:3d',
        "limit": 4,
    },
    {
        "group": "youtube",
        "cat": "YOUTUBE",
        "media": "언론기사",
        "query": '(유튜브 알고리즘 OR 유튜브 크리에이터 OR 유튜브 쇼핑 OR 숏폼 수익 OR 유튜브 광고주) when:4d',
        "limit": 4,
    },
    {
        "group": "etc",
        "cat": "기타 · 서울랜드",
        "media": "언론기사",
        "must_include": True,
        "query": '("서울랜드" OR 서울랜드 테마파크 OR 서울랜드 행사 OR 서울랜드 축제) when:14d',
        "limit": 3,
    },
    {
        "group": "etc",
        "cat": "기타 · 문화·마케팅",
        "media": "언론기사",
        "query": '(문화 콘텐츠 산업 OR 브랜드 마케팅 캠페인 OR 인스타그램 릴스 광고 OR 테마파크 전시) when:4d',
        "limit": 3,
    },
]

# 직접 RSS 피드 (해외 핵심 2건으로 압축)
DIRECT_RSS_FEEDS = [
    {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "group": "ai", "cat": "AI · 글로벌", "media": "언론기사", "limit": 1},
    {"name": "Variety Digital", "url": "https://variety.com/v/digital/feed/", "group": "drama", "cat": "드라마 · 글로벌", "media": "언론기사", "limit": 1},
]

# ==========================================================
# 유튜브 채널 분석 트래킹 리스트
# 1) 메가 채널: 총 35개 고유 채널 (월~일 요일별 5개씩, 전일 업로드 → 익일 리포트 반영)
# 2) 경쟁 채널: 우리 회사 IP(일루황·살찐삼촌·뭐먹사)와 경쟁하는 타사 푸드·리뷰·먹방 채널
# 3) 화제/급상승 신규·역주행 채널
# ==========================================================
OUR_OWN_CHANNELS = ("일루황", "살찐삼촌", "쌀찐삼촌", "뭐먹사")

# 키 = 업로드 기준 요일 (0=월 ~ 6=일). 리포트는 전일((today-1)%7) 배정 5개 채널의 단기 지표를 분석!
MEGA_CHANNELS_BY_WEEKDAY = {
    0: ["짠한형 신동엽", "삼프로TV", "피식대학", "성시경 먹을텐데", "워크맨"],                 # 월 업로드 → 화 리포트
    1: ["노빠꾸탁재훈", "뜬뜬 핑계고", "슈카월드", "침착맨", "숏박스"],                         # 화 업로드 → 수 리포트
    2: ["또간집 스튜디오수제", "채널십오야", "빠니보틀", "문명특급", "요정재형"],                # 수 업로드 → 목 리포트
    3: ["집대성", "곽튜브", "최화정 안녕하세요", "홍석천의 보석함", "조현아의 목요일 밤"],       # 목 업로드 → 금 리포트
    4: ["쯔양 tzuyang", "백종원 PAIK JONG WON", "유퀴즈 디글", "안성재 셰프", "풍자 또간집"],    # 금 업로드 → 토 리포트
    5: ["나혼자산다 MBCentertainment", "런닝맨 SBS", "놀면 뭐하니", "미미미누", "김종국 GYM JONG KOOK"],  # 토 업로드 → 일 리포트
    6: ["지식한입", "셜록현준", "EO 이오", "안될과학", "너덜트"],                               # 일 업로드 → 월 리포트
}

# 우리 회사 IP(일루황·살찐삼촌·뭐먹사)와 카테고리가 겹치는 타사 경쟁 채널 풀 (매일 요일별 4개 로테이션)
COMPETITOR_CHANNELS_POOL = [
    {"keyword": "육식맨 YOOXICMAN", "vs": "vs 살찐삼촌·일루황 (고기/요리)"},
    {"keyword": "승우아빠", "vs": "vs 뭐먹사·일루황 (신상/푸드리뷰)"},
    {"keyword": "정육왕", "vs": "vs 살찐삼촌 (육류/맛집리뷰)"},
    {"keyword": "떡볶퀸", "vs": "vs 뭐먹사 (분식/신상비교)"},
    {"keyword": "섬마을훈태", "vs": "vs 살찐삼촌·뭐먹사 (맛집/먹방)"},
    {"keyword": "취요남", "vs": "vs 일루황·살찐삼촌 (요리/레시피)"},
    {"keyword": "히밥 heebab", "vs": "vs 뭐먹사 (대식/푸드예능)"},
    {"keyword": "입짧은햇님", "vs": "vs 뭐먹사 (먹방/신상리뷰)"},
    {"keyword": "맛객리우", "vs": "vs 일루황 (맛집/가성비검증)"},
    {"keyword": "1분요리 뚝딱이형", "vs": "vs 살찐삼촌 (간편요리/숏폼)"},
    {"keyword": "이상한 과자가게", "vs": "vs 뭐먹사 (디저트/신상)"},
    {"keyword": "비밀이야 bimirya", "vs": "vs 일루황 (미식/맛집탐방)"},
]

YOUTUBE_TRACKING_DB_PATH = DATA_DIR / "youtube_tracking_db.json"

RISING_QUERIES = [
    {"keyword": "요즘 뜨는 유튜브 채널 역주행 화제", "label": "화제/역주행 채널"},
    {"keyword": "구독자 급상승 신규 유튜버 먹방 예능 리뷰", "label": "급상승 신규 채널"},
]

# 광고(PPL / 커머스) 감지 키워드
PPL_MARKERS = [
    "유료광고", "유료 광고", "제작지원", "제작 지원", "협찬", "광고 포함",
    "소정의 원고료", "제품을 제공받아", "브랜디드", "#광고", "[광고]", "(광고)", "PPL"
]
COMMERCE_MARKERS = [
    "공동구매", "공구", "구매 링크", "할인코드", "할인 코드", "유튜브 쇼핑",
    "특가", "스토어", "스마트스토어", "자사몰", "쿠팡파트너스", "프로모션 코드"
]

# 공공 입찰 & 지원사업 핵심 키워드 (영상제작·AI 영상·협찬·PPL·드라마·콘텐츠 제작 전면 포함)
GOV_KEYWORDS = [
    "영상제작", "영상 제작", "AI 영상", "홍보영상", "홍보 영상", "동영상",
    "협찬", "PPL", "간접광고", "드라마", "웹드라마", "숏폼", "콘텐츠 제작", "콘텐츠제작",
    "유튜브", "SNS", "브랜디드", "방송", "다큐", "미디어", "OTT", "뉴미디어", "크리에이터",
    "AI", "인공지능", "콘텐츠", "영상", "마케팅", "홍보", "캠페인", "플랫폼", "IP", "디지털", "문화"
]
GOV_MIN_BUDGET_KRW = 100_000_000
GOV_STRATEGIC_KEYWORDS = [
    "영상제작", "영상 제작", "AI 영상", "홍보영상", "협찬", "PPL", "드라마", "웹드라마",
    "콘텐츠 제작", "콘텐츠제작", "유튜브", "숏폼", "AI", "인공지능", "콘텐츠", "IP", "크리에이터", "마케팅"
]
