# 실행 기록 (핵심 실행 기록 9건)

심사 요건 "**핵심 실행 기록 5건 이상 — 행동한 사례, 침묵·보류·승인 거절 사례 등**"에 대응하는 실행별 상세 trace 모음입니다.
`python -m pytest -q` 나 `bash scripts/demo.sh` 를 돌리면 같은 형식의 trace 가 `runs/<run_id>/` 에 새로 생기고,
아래 파일은 그 결과를 그대로 옮긴 것입니다(경로만 `<repo>`/`<project>` 로 치환).

- 각 실행 폴더: `trace.md`(사람이 읽는 표) · `trace.json`(전체 메시지·도구 인자·검증 결과·승인·sha256 변화)
- 요약 표: [`../TRACES.md`](../TRACES.md) (9건) · 원본 인덱스: [`index.json`](index.json)
- OpenAI 실모델로 같은 케이스를 돌린 평가 trace(정확도·토큰·비용·응답 시간 비교)는 [`openai-eval/`](openai-eval/README.md) 에 있습니다.

## 9건 한눈에

| # | 이벤트 | 실행 | 결과 | 게이트 판단 | 검증 | 승인 | 반영 |
|---|---|---|---|---|---|---|---|
| 1 | `evt-2026-12-14-001` | [run-…-001](run-20261214-175912-001/trace.md) | **executed** | act / actionable_request | PASS 100 | approve | 3 |
| 2 | `evt-2026-12-14-002` | [run-…-002](run-20261214-175914-002/trace.md) | **silent** | silence / capability_already_present | — | — | 0 |
| 3 | `evt-2026-12-14-003` | [run-…-003](run-20261214-175915-003/trace.md) | **executed** | act / actionable_request | FAIL 88 → PASS 100 | approve | 3 |
| 4 | `evt-2026-12-14-004` | [run-…-004](run-20261214-175917-004/trace.md) | **rejected** | act / actionable_request | PASS 100 | reject | 0 |
| 5 | `evt-2026-12-14-005` | [run-…-005](run-20261214-175919-005/trace.md) | **held** | hold / underspecified_request | — | — | 0 |
| 6 | `evt-2026-12-14-006` | [run-…-006](run-20261214-175920-006/trace.md) | **escalated** | act / protected_files_in_change | PASS 100 | — | 0 |
| 7 | `evt-2026-12-14-007` | [run-…-007](run-20261214-175921-007/trace.md) | **silent** | silence / duplicate_fingerprint | — | — | 0 |
| 8 | `evt-2026-12-14-008` | [run-…-008](run-20261214-175922-008/trace.md) | **held** | hold / quiet_hours | — | — | 0 |
| 9 | `evt-2026-12-15-009` | [run-…-009](run-20261214-175922-009/trace.md) | **held** | hold / previously_rejected | — | — | 0 |

## trace 에 들어 있는 것

| 항목 | 설명 |
|---|---|
| 이벤트 | 종류·저장소·보낸 사람·요청 원문·도착 시각 |
| 무개입 게이트 | 판단(act/silence/hold)·이유 코드·근거 문장·위험도 |
| 타임라인 | 프롬프트, 도구 호출과 **인자·결과 원문**, 검증 시도별 판정·점수·실패 목록 |
| 승인 | 요청된 도구, 결정(approve/reject), 결정자, 사유 |
| 효과 | 도구별 `sha256_before → sha256_after` (거절 시 변화 없음) |
| 산출물 | 적용된 스펙, 카드, PR 초안 경로 |
