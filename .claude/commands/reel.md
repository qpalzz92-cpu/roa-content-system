---
description: 한 줄 주제로 ROA 릴스 콘텐츠 1개를 완성해서 저장한다
argument-hint: <릴스 주제 한 줄>
---

# /reel — ROA 릴스 콘텐츠 생성

주제/경험: **$ARGUMENTS**

`reels-planner` 스킬(`.claude/skills/reels-planner/SKILL.md`)의 **내부 실행 순서 1~19**를 그대로 따른다.
반드시 `CLAUDE.md`(브랜드 사실)와 `knowledge/reels_core_knowledge.md`(제작 기준 §1~§31)를 적용한다.

- 주제가 비어 있으면 → 주제 5개를 제안한다(바이럴 2/신뢰 2/하이브리드 1).
- 사용자가 "원고만"/"주제 5개"/"기획안"이라고 하면 §30 출력 규칙을 따른다. 기본은 기획안 + 저장.
- 없는 수치·사실은 절대 만들지 않는다. 애매하면 짧게 되묻는다.
- 완료 후 저장된 콘텐츠 ID를 알리고, 촬영 뒤 `/analyze <ID>`로 분석하라고 안내한다.
