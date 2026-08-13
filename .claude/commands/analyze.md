---
description: 업로드된 콘텐츠의 성과를 분석하고 다음 아이디어를 만들어 DB에 기록한다
argument-hint: <콘텐츠 ID 예: ROA-001>
---

# /analyze — 성과 분석

대상: **$ARGUMENTS**

`CLAUDE.md`의 성과 해석 원칙(§10, §11)을 따른다.

## 1단계 — 콘텐츠 불러오기
```bash
python scripts/store.py get $ARGUMENTS
```
콘텐츠가 없으면 사용자에게 알린다.

## 2단계 — 성과 데이터 확인
콘텐츠에 성과 숫자가 없으면 사용자에게 **아래만** 입력받는다 (Instagram Insights가 원본):
- 조회수 / 저장 / 공유 / 팔로우 증가
- 주요 댓글 (있으면 원문 그대로 붙여달라고 요청)

이미 있으면 그대로 사용한다.

## 3단계 — 분석
단순 조회수만 보지 않는다. 확산(조회·공유) / 가치(저장·댓글) / 개인브랜드(팔로우) 관점을 함께 본다.
다음을 도출한다:
- **성과 평가**: 종합 판단(조회수 낮아도 팔로우·반응 강하면 좋은 콘텐츠).
- **잘된 이유** / **아쉬운 이유**
- **어떤 타겟이 반응했는지** / **어떤 표현이 반응했는지**
- **댓글 인사이트**: 반복되는 고객 고민/실제 언어. 고객이 쓴 표현을 그대로 뽑아 저장.
- **다음 콘텐츠 아이디어 3~5개**: 가능하면 댓글의 실제 표현을 후킹으로 활용.

## 4단계 — 사용자에게 출력
분석 결과를 읽기 좋게 정리해 보여준다.

## 5단계 — DB 기록
아래 필드를 JSON으로 만들어 업데이트한다. 상태를 "업로드완료"로, 업로드일이 없으면 오늘로 채운다.
```bash
python scripts/store.py update $ARGUMENTS --file /tmp/claude-0/-home-user-roa-content-system/43bfdfef-a9c8-5430-98e0-2f0be4bc3711/scratchpad/analyze.json
```
JSON 필드: `status, upload_date, views, saves, shares, follows, eval, why_good, why_weak, comment_insight, customer_words, repeat_q, next_ideas, reusable`
- `reusable`은 "가능/부분 가능/불가" 중 하나.

## 6단계 — 마무리
기록 완료를 알리고, 다음 아이디어 중 하나를 `/reel`로 바로 만들 수 있다고 안내한다.
