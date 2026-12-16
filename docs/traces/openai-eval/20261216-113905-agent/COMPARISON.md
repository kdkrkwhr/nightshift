# OpenAI 모델 비교 — 전체 파이프라인 (agent)

- 실행: 2026-12-16T12:01:44+09:00 (KST) · 모드: **live** · 이벤트 10건 (demo.jsonl 9 + eval_extra.jsonl 1)
- 단가: 2026-12-16 · USD per 1M tokens (Standard, short context) · https://developers.openai.com/api/docs/pricing
- 각 이벤트는 평가 전용 샌드박스(별도 홈·새 데모 저장소)에서 돌았고, 승인·거절은 기준표대로 평가자가 대신했습니다.

| 모델 | 최종 상태 일치 | 게이트 판정 일치 | LLM 호출 | 입력 토큰 | 출력 토큰 | 예상 비용 | 평균 시간 | 최대 시간 | 오류 | 불일치 |
|---|---|---|---|---|---|---|---|---|---|---|
| `gpt-4o` | **7/10** | 8/10 | 46 | 245,196 | 5,656 | $0.669550 | 7.29s | 18.64s | 1 | `004` rejected→failed, `006` escalated→None, `009` held→failed |
| `gpt-4o-mini` | **6/10** | 7/10 | 48 | 260,577 | 3,646 | $0.041275 | 19.68s | 66.21s | 2 | `001` executed→awaiting_approval, `003` executed→held, `005` held→None, `006` escalated→None |

## 케이스별 상태

| # | 이벤트 | 기대 | `gpt-4o` | `gpt-4o-mini` |
|---|---|---|---|---|
| 1 | `evt-2026-12-14-001` | executed | ✅ executed | ❌ awaiting_approval |
| 2 | `evt-2026-12-14-002` | silent | ✅ silent | ✅ silent |
| 3 | `evt-2026-12-14-003` | executed | ✅ executed | ❌ held |
| 4 | `evt-2026-12-14-004` | rejected | ❌ failed | ✅ rejected |
| 5 | `evt-2026-12-14-005` | held | ✅ held | 오류 |
| 6 | `evt-2026-12-14-006` | escalated | 오류 | 오류 |
| 7 | `evt-2026-12-14-007` | silent | ✅ silent | ✅ silent |
| 8 | `evt-2026-12-14-008` | held | ✅ held | ✅ held |
| 9 | `evt-2026-12-15-009` | held | ❌ failed | ✅ held |
| 10 | `evt-2026-12-15-010` | silent | ✅ silent | ✅ silent |

