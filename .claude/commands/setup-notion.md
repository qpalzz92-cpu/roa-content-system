---
description: Notion 연동을 최초 1회 설정하고 ROA 콘텐츠 DB를 자동 생성한다
argument-hint: (선택) Notion 페이지 ID 또는 링크
---

# /setup-notion — Notion 연동 설정

사용자가 Notion과 연동하려 할 때 실행한다. **사용자가 해야 하는 일만 아주 쉽게, 한 번에 하나씩** 안내한다.

## 진행

### 1. 현재 상태 확인
```bash
python scripts/store.py status
```
이미 연동돼 있으면 그 사실을 알리고 끝낸다.

### 2. 통합(Integration) 토큰 안내
아래를 순서대로 사용자에게 안내한다 (한 번에 다 쏟아내지 말고 단계별로):
1. https://www.notion.so/my-integrations 접속 → **New integration** 생성 (이름: 예 "ROA 콘텐츠").
2. 생성 후 나오는 **Internal Integration Secret** (`secret_...` 또는 `ntn_...`) 복사.
3. 프로젝트의 `config/notion.example.json` 을 복사해 `config/notion.json` 을 만들고 그 안에 토큰을 붙여넣기.
   - 사용자가 토큰을 채팅에 붙여주면, 내가 대신 `config/notion.json`을 만들어 준다.

### 3. 페이지 준비 + 공유
1. Notion에서 DB를 넣을 **아무 페이지**나 하나 연다(또는 새로 만든다).
2. 그 페이지 우측 상단 `•••` → **Connections(연결)** → 방금 만든 통합을 추가.
3. 그 페이지의 링크를 복사해 채팅에 붙여준다.
   - 링크 예: `https://www.notion.so/제목-<32자리 ID>` — 뒤의 32자리가 페이지 ID.

### 4. DB 자동 생성
사용자가 준 페이지 링크/ID에서 페이지 ID(32자 hex)를 추출해 실행한다:
```bash
python scripts/store.py setup-notion --page <PAGE_ID>
```
성공하면 `config/notion.json`에 database_id가 자동 저장되고, 로컬에 있던 콘텐츠는 Notion으로 이전된다.

### 5. 확인
```bash
python scripts/store.py status
```
"Notion 연동됨"이 나오면 완료. 이후 `/reel`, `/analyze` 등이 자동으로 Notion에 저장된다고 안내한다.

## 주의
- `config/notion.json` 은 `.gitignore`로 커밋되지 않는다(토큰 보호). 사용자에게 토큰을 저장소에 올리지 말라고 안내한다.
- 오류(401/404)가 나면 대부분 "통합을 페이지에 연결(공유)하지 않음"이 원인이다. 3-2 단계를 다시 확인시킨다.
