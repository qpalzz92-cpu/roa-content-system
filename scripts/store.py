#!/usr/bin/env python3
"""ROA 콘텐츠 저장/조회 엔진.

- Notion이 설정돼 있으면 Notion "ROA 콘텐츠 DB"에 저장하고,
  아직이면 data/content-local.json 에 로컬 저장한다.
- 외부 라이브러리 없이 파이썬 표준 라이브러리(urllib)만 사용한다.
  (별도 pip install 불필요)

CLI:
  python scripts/store.py list
  python scripts/store.py get ROA-001
  python scripts/store.py add --file payload.json
  python scripts/store.py update ROA-001 --file payload.json
  python scripts/store.py setup-notion --page <NOTION_PAGE_ID>
  python scripts/store.py status
"""

import json
import os
import sys
import urllib.request
import urllib.error

# ---------------------------------------------------------------------------
# 경로 설정
# ---------------------------------------------------------------------------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "notion.json")
LOCAL_DB_PATH = os.path.join(ROOT, "data", "content-local.json")

NOTION_VERSION = "2022-06-28"
NOTION_BASE = "https://api.notion.com/v1"

# ---------------------------------------------------------------------------
# 콘텐츠 표준 필드
#   key: 내부 필드명 (JSON payload에서 사용)
#   (notion property name, notion type)
# ---------------------------------------------------------------------------
FIELDS = [
    # 기본 정보
    ("content_id",   "콘텐츠 ID",        "rich_text"),
    ("title",        "콘텐츠 제목",       "title"),
    ("status",       "상태",             "select"),
    ("created_date", "생성일",           "date"),
    ("upload_date",  "업로드일",          "date"),
    ("post_url",     "게시물 링크",       "url"),
    # 콘텐츠 전략
    ("content_type", "콘텐츠 유형",       "select"),
    ("angle",        "콘텐츠 앵글",       "multi_select"),
    ("target",       "타겟",             "rich_text"),
    ("core_problem", "핵심 문제",         "rich_text"),
    ("core_message", "핵심 메시지",       "rich_text"),
    ("purpose",      "콘텐츠 목적",       "rich_text"),
    ("linked_biz",   "연결 사업/상품",     "rich_text"),
    # 실제 콘텐츠
    ("fixed_phrase", "고정문구",          "rich_text"),
    ("script",       "릴스 원고",         "rich_text"),
    ("caption",      "캡션",             "rich_text"),
    ("cta",          "CTA",             "select"),
    ("shooting",     "촬영 아이디어",      "rich_text"),
    ("first_scene",  "첫 장면 아이디어",   "rich_text"),
    # 성과 기록 (최소한)
    ("views",        "조회수",           "number"),
    ("saves",        "저장",             "number"),
    ("shares",       "공유",             "number"),
    ("follows",      "팔로우 증가",       "number"),
    # 콘텐츠 학습 데이터 (가장 중요)
    ("eval",         "성과 평가",         "rich_text"),
    ("why_good",     "잘된 이유",         "rich_text"),
    ("why_weak",     "아쉬운 이유",        "rich_text"),
    ("comment_insight", "댓글 인사이트",   "rich_text"),
    ("customer_words",  "고객 실제 표현",  "rich_text"),
    ("repeat_q",     "반복 질문",         "rich_text"),
    ("next_ideas",   "다음 콘텐츠 아이디어", "rich_text"),
    ("reusable",     "재활용 가능 여부",   "select"),
]

STATUS_OPTIONS = ["아이디어", "기획완료", "촬영예정", "촬영완료", "편집중", "업로드완료"]
TYPE_OPTIONS = ["바이럴 확산형", "신뢰 구축형", "하이브리드형"]
ANGLE_OPTIONS = [
    "대표 관점", "실제 경험", "사업 의사결정", "시스템화", "직원/조직",
    "매출/수익구조", "사업 확장", "브랜딩", "마케팅", "상품기획",
    "과정 공개", "실패/개선", "고객 심리",
]
CTA_OPTIONS = ["팔로우", "저장", "공유", "댓글", "무료자료", "프로필 방문"]
REUSABLE_OPTIONS = ["가능", "부분 가능", "불가"]

FIELD_KEYS = [f[0] for f in FIELDS]
KEY_TO_PROP = {f[0]: (f[1], f[2]) for f in FIELDS}


# ---------------------------------------------------------------------------
# 설정 로드
# ---------------------------------------------------------------------------
def load_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    # 환경변수 fallback
    token = os.environ.get("NOTION_TOKEN")
    db = os.environ.get("NOTION_DATABASE_ID")
    if token:
        return {"token": token, "database_id": db}
    return None


def notion_ready(cfg):
    return bool(cfg and cfg.get("token") and cfg.get("database_id"))


# ---------------------------------------------------------------------------
# Notion API helper
# ---------------------------------------------------------------------------
def notion_request(method, path, token, body=None):
    url = NOTION_BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Notion-Version", NOTION_VERSION)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise SystemExit(
            f"[Notion 오류] {exc.code}: {detail}\n"
            "→ 토큰이 유효한지, 통합(integration)이 해당 페이지/DB에 연결(공유)됐는지 확인하세요."
        )
    except urllib.error.URLError as exc:
        raise SystemExit(f"[네트워크 오류] Notion에 연결할 수 없습니다: {exc.reason}")


# ---------------------------------------------------------------------------
# Record <-> Notion property 변환
# ---------------------------------------------------------------------------
def _rt(text):
    text = "" if text is None else str(text)
    # Notion rich_text 단일 블록 2000자 제한 → 안전하게 잘라 여러 블록으로
    chunks = [text[i:i + 1900] for i in range(0, len(text), 1900)] or [""]
    return [{"type": "text", "text": {"content": c}} for c in chunks]


def record_to_properties(rec):
    props = {}
    for key, (name, typ) in KEY_TO_PROP.items():
        if key not in rec or rec[key] in (None, "", []):
            continue
        val = rec[key]
        if typ == "title":
            props[name] = {"title": _rt(val)}
        elif typ == "rich_text":
            props[name] = {"rich_text": _rt(val)}
        elif typ == "select":
            props[name] = {"select": {"name": str(val)}}
        elif typ == "multi_select":
            items = val if isinstance(val, list) else [val]
            props[name] = {"multi_select": [{"name": str(v)} for v in items if v]}
        elif typ == "number":
            try:
                props[name] = {"number": float(val)}
            except (TypeError, ValueError):
                pass
        elif typ == "date":
            props[name] = {"date": {"start": str(val)}}
        elif typ == "url":
            props[name] = {"url": str(val)}
    return props


def _plain(rich):
    return "".join(r.get("plain_text", "") for r in (rich or []))


def properties_to_record(props):
    rec = {}
    for key, (name, typ) in KEY_TO_PROP.items():
        p = props.get(name)
        if not p:
            continue
        if typ == "title":
            rec[key] = _plain(p.get("title"))
        elif typ == "rich_text":
            rec[key] = _plain(p.get("rich_text"))
        elif typ == "select":
            sel = p.get("select")
            rec[key] = sel.get("name") if sel else None
        elif typ == "multi_select":
            rec[key] = [o["name"] for o in p.get("multi_select", [])]
        elif typ == "number":
            rec[key] = p.get("number")
        elif typ == "date":
            d = p.get("date")
            rec[key] = d.get("start") if d else None
        elif typ == "url":
            rec[key] = p.get("url")
    return rec


# ---------------------------------------------------------------------------
# 페이지 본문(children) — 사람이 읽기 좋은 레이아웃
# ---------------------------------------------------------------------------
def _h2(t):
    return {"object": "block", "type": "heading_2",
            "heading_2": {"rich_text": _rt(t)}}


def _para(t):
    return {"object": "block", "type": "paragraph",
            "paragraph": {"rich_text": _rt(t)}}


def record_to_children(rec):
    blocks = []
    layout = [
        ("콘텐츠 목적", "purpose"),
        ("타겟", "target"),
        ("핵심 문제", "core_problem"),
        ("핵심 메시지", "core_message"),
        ("고정문구", "fixed_phrase"),
        ("릴스 원고", "script"),
        ("캡션", "caption"),
        ("CTA", "cta"),
        ("촬영 아이디어", "shooting"),
        ("첫 장면 아이디어", "first_scene"),
        ("댓글 인사이트", "comment_insight"),
        ("성과 분석", None),  # composite
        ("다음 콘텐츠", "next_ideas"),
    ]
    for heading, key in layout:
        if key is None and heading == "성과 분석":
            good = rec.get("why_good")
            weak = rec.get("why_weak")
            if not (good or weak):
                continue
            blocks.append(_h2(heading))
            if good:
                blocks.append(_para(f"왜 잘됐는지: {good}"))
            if weak:
                blocks.append(_para(f"왜 약했는지: {weak}"))
            continue
        val = rec.get(key)
        if val in (None, "", []):
            continue
        blocks.append(_h2(heading))
        blocks.append(_para(val if isinstance(val, str) else ", ".join(map(str, val))))
    return blocks[:100]  # Notion children 한도


# ---------------------------------------------------------------------------
# 로컬 저장소
# ---------------------------------------------------------------------------
def load_local():
    if os.path.exists(LOCAL_DB_PATH):
        with open(LOCAL_DB_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    return []


def save_local(records):
    os.makedirs(os.path.dirname(LOCAL_DB_PATH), exist_ok=True)
    with open(LOCAL_DB_PATH, "w", encoding="utf-8") as fh:
        json.dump(records, fh, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# ID 부여
# ---------------------------------------------------------------------------
def next_id(existing_ids):
    nums = []
    for cid in existing_ids:
        if cid and cid.startswith("ROA-"):
            try:
                nums.append(int(cid.split("-")[1]))
            except (IndexError, ValueError):
                pass
    n = (max(nums) + 1) if nums else 1
    return f"ROA-{n:03d}"


# ---------------------------------------------------------------------------
# 통합 API (Notion 우선, 없으면 로컬)
# ---------------------------------------------------------------------------
def list_all(cfg):
    if notion_ready(cfg):
        results, cursor = [], None
        while True:
            body = {"page_size": 100}
            if cursor:
                body["start_cursor"] = cursor
            data = notion_request(
                "POST", f"/databases/{cfg['database_id']}/query", cfg["token"], body)
            for page in data.get("results", []):
                rec = properties_to_record(page.get("properties", {}))
                rec["_notion_page_id"] = page["id"]
                results.append(rec)
            if data.get("has_more"):
                cursor = data.get("next_cursor")
            else:
                break
        results.sort(key=lambda r: r.get("content_id") or "")
        return results
    return load_local()


def get_one(cfg, content_id):
    for rec in list_all(cfg):
        if rec.get("content_id") == content_id:
            return rec
    return None


def add(cfg, rec):
    existing = list_all(cfg)
    ids = [r.get("content_id") for r in existing]
    if not rec.get("content_id"):
        rec["content_id"] = next_id(ids)
    rec.setdefault("status", "아이디어")
    if notion_ready(cfg):
        body = {
            "parent": {"database_id": cfg["database_id"]},
            "properties": record_to_properties(rec),
            "children": record_to_children(rec),
        }
        page = notion_request("POST", "/pages", cfg["token"], body)
        rec["_notion_page_id"] = page["id"]
    else:
        existing.append(rec)
        save_local(existing)
    return rec


def update(cfg, content_id, patch):
    if notion_ready(cfg):
        target = get_one(cfg, content_id)
        if not target:
            raise SystemExit(f"[오류] {content_id} 콘텐츠를 찾을 수 없습니다.")
        page_id = target["_notion_page_id"]
        notion_request("PATCH", f"/pages/{page_id}", cfg["token"],
                       {"properties": record_to_properties(patch)})
        # 성과 분석 관련 본문 블록 추가 (append)
        extra = record_to_children({k: patch[k] for k in patch
                                    if k in ("comment_insight", "why_good", "why_weak", "next_ideas")})
        if extra:
            notion_request("PATCH", f"/blocks/{page_id}/children", cfg["token"],
                           {"children": extra})
        merged = dict(target)
        merged.update(patch)
        return merged
    records = load_local()
    for rec in records:
        if rec.get("content_id") == content_id:
            rec.update(patch)
            save_local(records)
            return rec
    raise SystemExit(f"[오류] {content_id} 콘텐츠를 찾을 수 없습니다.")


# ---------------------------------------------------------------------------
# Notion DB 생성 (setup)
# ---------------------------------------------------------------------------
def build_db_schema():
    props = {}
    for key, (name, typ) in KEY_TO_PROP.items():
        if typ == "title":
            props[name] = {"title": {}}
        elif typ == "rich_text":
            props[name] = {"rich_text": {}}
        elif typ == "number":
            props[name] = {"number": {"format": "number"}}
        elif typ == "date":
            props[name] = {"date": {}}
        elif typ == "url":
            props[name] = {"url": {}}
        elif typ == "select":
            opts = {"상태": STATUS_OPTIONS, "콘텐츠 유형": TYPE_OPTIONS,
                    "CTA": CTA_OPTIONS, "재활용 가능 여부": REUSABLE_OPTIONS}.get(name, [])
            props[name] = {"select": {"options": [{"name": o} for o in opts]}}
        elif typ == "multi_select":
            props[name] = {"multi_select": {"options": [{"name": o} for o in ANGLE_OPTIONS]}}
    return props


def setup_notion(page_id):
    cfg = load_config()
    if not cfg or not cfg.get("token"):
        raise SystemExit(
            "[설정 필요] config/notion.json 에 token이 없습니다.\n"
            "  config/notion.example.json 을 복사해 config/notion.json 을 만들고\n"
            "  Notion 통합 토큰(secret_...)을 넣은 뒤 다시 실행하세요."
        )
    token = cfg["token"]
    body = {
        "parent": {"type": "page_id", "page_id": page_id},
        "title": [{"type": "text", "text": {"content": "ROA 콘텐츠 DB"}}],
        "properties": build_db_schema(),
    }
    db = notion_request("POST", "/databases", token, body)
    db_id = db["id"]
    cfg["database_id"] = db_id
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    print(f"[성공] Notion 'ROA 콘텐츠 DB' 생성 완료. database_id = {db_id}")

    # 로컬에 쌓인 콘텐츠를 Notion으로 이전
    local = load_local()
    if local:
        print(f"[이전] 로컬 콘텐츠 {len(local)}개를 Notion으로 옮깁니다...")
        for rec in local:
            rec.pop("_notion_page_id", None)
            notion_request("POST", "/pages", token, {
                "parent": {"database_id": db_id},
                "properties": record_to_properties(rec),
                "children": record_to_children(rec),
            })
        # 백업 후 로컬 비우기
        backup = LOCAL_DB_PATH + ".migrated"
        os.rename(LOCAL_DB_PATH, backup)
        print(f"[이전 완료] 로컬 파일은 {os.path.basename(backup)} 로 백업했습니다.")
    print("이제 /reel, /ideas, /analyze, /insights 가 Notion과 연동됩니다.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _read_payload(args):
    if "--file" in args:
        path = args[args.index("--file") + 1]
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    # stdin
    return json.load(sys.stdin)


def main(argv):
    if not argv:
        print(__doc__)
        return
    cmd = argv[0]
    cfg = load_config()

    if cmd == "status":
        if notion_ready(cfg):
            print(f"Notion 연동됨. database_id = {cfg['database_id']}")
        elif cfg and cfg.get("token"):
            print("토큰은 있으나 database_id가 없습니다. `setup-notion --page <PAGE_ID>` 를 실행하세요.")
        else:
            print("Notion 미설정 — 로컬(data/content-local.json)에 저장 중입니다.")
        print(f"저장된 콘텐츠 수: {len(list_all(cfg))}")

    elif cmd == "list":
        print(json.dumps(list_all(cfg), ensure_ascii=False, indent=2))

    elif cmd == "get":
        rec = get_one(cfg, argv[1])
        print(json.dumps(rec, ensure_ascii=False, indent=2) if rec else "null")

    elif cmd == "add":
        rec = add(cfg, _read_payload(argv[1:]))
        print(json.dumps({"ok": True, "content_id": rec["content_id"]}, ensure_ascii=False))

    elif cmd == "update":
        content_id = argv[1]
        patch = _read_payload(argv[2:])
        rec = update(cfg, content_id, patch)
        print(json.dumps({"ok": True, "content_id": content_id}, ensure_ascii=False))

    elif cmd == "setup-notion":
        page_id = argv[argv.index("--page") + 1]
        setup_notion(page_id)

    else:
        print(f"알 수 없는 명령: {cmd}")
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
