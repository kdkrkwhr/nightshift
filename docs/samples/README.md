# 실행 기록 표본 (verbatim)

`bash scripts/demo.sh` 를 한 번 실행한 결과를 **가공 없이** 복사한 것입니다. 실행하지 않고도
"무엇이 만들어지는지"를 바로 볼 수 있게 두었습니다. 직접 재현하면 `runs/`, `work/`, `board/`,
`outbox/` 가 같은 모양으로 다시 생성됩니다.

| 파일 | 무엇 |
|---|---|
| `evt-2026-12-14-00N.md` | 이벤트별 실행 trace (타임라인·검증 루프·승인·효과·sha256) |
| `artifacts/trace-run-003.json` | 가장 중요한 실행(FAIL 88 → PASS 100)의 전체 trace JSON |
| `artifacts/spec-2026-12-14-partial-refund.md` | 승인 후 저장소 `specs/` 에 적용된 1차 스펙 |
| `artifacts/spec-2026-12-14-partial-refund-v2.md` | 정정 반영 스펙(검증 실패 후 수정본) |
| `artifacts/spec-2026-12-14-lock-refresh.md` | 보호 파일(lock) 변경용 스펙 — 적용되지 않고 보류된 산출물 |
| `artifacts/card-NS-001.md`, `card-NS-002.md` | Agent Hub 칸반에 올라간 작업지시서 |
| `artifacts/board.json` | 승인 후의 보드 상태 (거절 건은 카드가 없다) |
| `artifacts/pr-draft-sample.json` | push 하지 않는 PR 초안(`dry_run: true`, `body_file` 포함) |
| `artifacts/pr-body-sample.md` | GitHub PR 본문에 바로 붙여넣거나 `gh pr create --body-file`에 넣는 본문 |
| `artifacts/morning-brief-sample.md` | 출근해서 보는 아침 요약 `MORNING_BRIEF.md` (승인 대기, 침묵·보류 사유, 생성된 파일) |
| `artifacts/question-evt-2026-12-14-005.md` | 범위 불명 요청에 대해 남긴 질문 1개 |
| `artifacts/question-evt-2026-12-14-008.md` | 조용한 시간(선호) 때문에 보류한 밤 요청의 질문 |

> 표본의 시각·run id 는 실행 시점에 따라 달라집니다. 내용(판정·점수·효과)은 같습니다.
