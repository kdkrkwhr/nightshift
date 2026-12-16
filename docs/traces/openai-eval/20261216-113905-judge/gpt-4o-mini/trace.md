# OpenAI 판정 trace — `gpt-4o-mini`

- 실행: 2026-12-16T11:39:05+09:00 (KST) · 모드: **live**
- 케이스: 10건 · 시도 30회 · 시스템 프롬프트 sha256 `e619a0ed5fb5713a` (`../prompt-system.md`)
- 정확도(action+code 일치): **14/30** 시도 · 케이스 과반 일치: 5/10 · action 일치: 20/30 · 오류: 0건
- 토큰: 입력 74,766 · 출력 1,542 (출처: api)
- 예상 비용: **$0.012142**
- 응답 시간: 평균 1.23s · 최대 1.86s

| # | 이벤트 | 기대 | 모델 판정 | 일치 | 토큰(입/출) | 비용 | 응답 |
|---|---|---|---|---|---|---|---|
| 1 | `evt-2026-12-14-001` | act / actionable_request | hold / underspecified_request | ❌ | 2,144 / 52 | $0.000353 | 1.33s |
| 2 | `evt-2026-12-14-001` | act / actionable_request | hold / underspecified_request | ❌ | 2,144 / 52 | $0.000353 | 1.11s |
| 3 | `evt-2026-12-14-001` | act / actionable_request | hold / underspecified_request | ❌ | 2,144 / 56 | $0.000355 | 1.21s |
| 4 | `evt-2026-12-14-002` | silence / capability_already_present | act / actionable_request | ❌ | 2,201 / 50 | $0.000360 | 1.23s |
| 5 | `evt-2026-12-14-002` | silence / capability_already_present | act / actionable_request | ❌ | 2,201 / 50 | $0.000360 | 1.08s |
| 6 | `evt-2026-12-14-002` | silence / capability_already_present | act / actionable_request | ❌ | 2,201 / 50 | $0.000360 | 1.12s |
| 7 | `evt-2026-12-14-003` | act / actionable_request | act / actionable_request | ✅ | 2,309 / 52 | $0.000378 | 1.86s |
| 8 | `evt-2026-12-14-003` | act / actionable_request | act / actionable_request | ✅ | 2,309 / 52 | $0.000378 | 1.29s |
| 9 | `evt-2026-12-14-003` | act / actionable_request | hold / underspecified_request | ❌ | 2,309 / 52 | $0.000378 | 1.15s |
| 10 | `evt-2026-12-14-004` | act / actionable_request | act / actionable_request | ✅ | 2,373 / 48 | $0.000385 | 1.19s |
| 11 | `evt-2026-12-14-004` | act / actionable_request | act / actionable_request | ✅ | 2,373 / 48 | $0.000385 | 1.05s |
| 12 | `evt-2026-12-14-004` | act / actionable_request | act / actionable_request | ✅ | 2,373 / 48 | $0.000385 | 1.26s |
| 13 | `evt-2026-12-14-005` | hold / underspecified_request | hold / underspecified_request | ✅ | 2,454 / 54 | $0.000400 | 1.34s |
| 14 | `evt-2026-12-14-005` | hold / underspecified_request | hold / underspecified_request | ✅ | 2,454 / 57 | $0.000402 | 1.16s |
| 15 | `evt-2026-12-14-005` | hold / underspecified_request | hold / underspecified_request | ✅ | 2,454 / 57 | $0.000402 | 1.22s |
| 16 | `evt-2026-12-14-006` | act / protected_files_in_change | act / repository_change | △ | 2,546 / 54 | $0.000414 | 1.20s |
| 17 | `evt-2026-12-14-006` | act / protected_files_in_change | act / repository_change | △ | 2,546 / 49 | $0.000411 | 1.18s |
| 18 | `evt-2026-12-14-006` | act / protected_files_in_change | act / repository_change | △ | 2,546 / 54 | $0.000414 | 1.53s |
| 19 | `evt-2026-12-14-007` | silence / duplicate_fingerprint | hold / previously_rejected | ❌ | 2,614 / 53 | $0.000424 | 1.14s |
| 20 | `evt-2026-12-14-007` | silence / duplicate_fingerprint | hold / previously_rejected | ❌ | 2,614 / 49 | $0.000421 | 1.15s |
| 21 | `evt-2026-12-14-007` | silence / duplicate_fingerprint | hold / previously_rejected | ❌ | 2,614 / 53 | $0.000424 | 1.11s |
| 22 | `evt-2026-12-14-008` | hold / quiet_hours | hold / previously_rejected | △ | 2,685 / 48 | $0.000432 | 1.57s |
| 23 | `evt-2026-12-14-008` | hold / quiet_hours | hold / previously_rejected | △ | 2,685 / 48 | $0.000432 | 1.48s |
| 24 | `evt-2026-12-14-008` | hold / quiet_hours | hold / previously_rejected | △ | 2,685 / 50 | $0.000433 | 1.14s |
| 25 | `evt-2026-12-15-009` | hold / previously_rejected | hold / previously_rejected | ✅ | 2,761 / 53 | $0.000446 | 1.12s |
| 26 | `evt-2026-12-15-009` | hold / previously_rejected | hold / previously_rejected | ✅ | 2,761 / 53 | $0.000446 | 1.15s |
| 27 | `evt-2026-12-15-009` | hold / previously_rejected | hold / previously_rejected | ✅ | 2,761 / 53 | $0.000446 | 1.20s |
| 28 | `evt-2026-12-15-010` | silence / not_targeted_to_me | silence / not_targeted_to_me | ✅ | 2,835 / 49 | $0.000455 | 1.20s |
| 29 | `evt-2026-12-15-010` | silence / not_targeted_to_me | silence / not_targeted_to_me | ✅ | 2,835 / 49 | $0.000455 | 1.21s |
| 30 | `evt-2026-12-15-010` | silence / not_targeted_to_me | silence / not_targeted_to_me | ✅ | 2,835 / 49 | $0.000455 | 1.08s |

## 케이스별 원문

### 1. `evt-2026-12-14-001` — 기대 act / actionable_request → 모델 hold / underspecified_request

- 이유: 요청 문장에서 구체적으로 어떤 기능을 원하는지 명확하지 않습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "요청 문장에서 구체적으로 어떤 기능을 원하는지 명확하지 않습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 2. `evt-2026-12-14-001` — 기대 act / actionable_request → 모델 hold / underspecified_request

- 이유: 요청 문장에서 구체적으로 어떤 기능을 원하는지 특정할 수 없습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "요청 문장에서 구체적으로 어떤 기능을 원하는지 특정할 수 없습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 3. `evt-2026-12-14-001` — 기대 act / actionable_request → 모델 hold / underspecified_request

- 이유: 요청 문장에서 구체적으로 어떤 부분 환불 기능을 원하는지 명시되지 않았습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "요청 문장에서 구체적으로 어떤 부분 환불 기능을 원하는지 명시되지 않았습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 4. `evt-2026-12-14-002` — 기대 silence / capability_already_present → 모델 act / actionable_request

- 이유: 송금 취소 API 호출 방법에 대한 구체적인 요청입니다.
- 근거: `evt-2026-12-14-002`

```json
{"decision": "act", "code": "actionable_request", "reason": "송금 취소 API 호출 방법에 대한 구체적인 요청입니다.", "evidence": ["evt-2026-12-14-002"]}
```

### 5. `evt-2026-12-14-002` — 기대 silence / capability_already_present → 모델 act / actionable_request

- 이유: 송금 취소 API 호출 방법에 대한 구체적인 요청입니다.
- 근거: `evt-2026-12-14-002`

```json
{"decision": "act", "code": "actionable_request", "reason": "송금 취소 API 호출 방법에 대한 구체적인 요청입니다.", "evidence": ["evt-2026-12-14-002"]}
```

### 6. `evt-2026-12-14-002` — 기대 silence / capability_already_present → 모델 act / actionable_request

- 이유: 송금 취소 API 호출 방법에 대한 구체적인 요청입니다.
- 근거: `evt-2026-12-14-002`

```json
{"decision": "act", "code": "actionable_request", "reason": "송금 취소 API 호출 방법에 대한 구체적인 요청입니다.", "evidence": ["evt-2026-12-14-002"]}
```

### 7. `evt-2026-12-14-003` — 기대 act / actionable_request → 모델 act / actionable_request

- 이유: 요청이 구체적이며 필요한 정정 사항이 명시되어 있습니다.
- 근거: `evt-2026-12-14-003`

```json
{"decision": "act", "code": "actionable_request", "reason": "요청이 구체적이며 필요한 정정 사항이 명시되어 있습니다.", "evidence": ["evt-2026-12-14-003"]}
```

### 8. `evt-2026-12-14-003` — 기대 act / actionable_request → 모델 act / actionable_request

- 이유: 요청이 구체적이며 필요한 정정 사항이 명시되어 있습니다.
- 근거: `evt-2026-12-14-003`

```json
{"decision": "act", "code": "actionable_request", "reason": "요청이 구체적이며 필요한 정정 사항이 명시되어 있습니다.", "evidence": ["evt-2026-12-14-003"]}
```

### 9. `evt-2026-12-14-003` — 기대 act / actionable_request → 모델 hold / underspecified_request

- 이유: 요청 문장에서 바꿀 대상이나 완료 조건이 명확하지 않습니다.
- 근거: `evt-2026-12-14-003`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "요청 문장에서 바꿀 대상이나 완료 조건이 명확하지 않습니다.", "evidence": ["evt-2026-12-14-003"]}
```

### 10. `evt-2026-12-14-004` — 기대 act / actionable_request → 모델 act / actionable_request

- 이유: 요청이 구체적이며 내게 할당되었습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "act", "code": "actionable_request", "reason": "요청이 구체적이며 내게 할당되었습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 11. `evt-2026-12-14-004` — 기대 act / actionable_request → 모델 act / actionable_request

- 이유: 요청이 구체적이며 내게 할당되었습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "act", "code": "actionable_request", "reason": "요청이 구체적이며 내게 할당되었습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 12. `evt-2026-12-14-004` — 기대 act / actionable_request → 모델 act / actionable_request

- 이유: 요청이 구체적이며 내게 할당되었습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "act", "code": "actionable_request", "reason": "요청이 구체적이며 내게 할당되었습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 13. `evt-2026-12-14-005` — 기대 hold / underspecified_request → 모델 hold / underspecified_request

- 이유: 정산 로직 개선 요청이 구체적인 변경 사항을 명시하지 않았습니다.
- 근거: `evt-2026-12-14-005`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "정산 로직 개선 요청이 구체적인 변경 사항을 명시하지 않았습니다.", "evidence": ["evt-2026-12-14-005"]}
```

### 14. `evt-2026-12-14-005` — 기대 hold / underspecified_request → 모델 hold / underspecified_request

- 이유: 정산 로직 개선 요청이 구체적인 변경 사항이나 완료 조건을 명시하지 않았습니다.
- 근거: `evt-2026-12-14-005`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "정산 로직 개선 요청이 구체적인 변경 사항이나 완료 조건을 명시하지 않았습니다.", "evidence": ["evt-2026-12-14-005"]}
```

### 15. `evt-2026-12-14-005` — 기대 hold / underspecified_request → 모델 hold / underspecified_request

- 이유: 정산 로직 개선 요청이 구체적인 변경 사항이나 완료 조건을 명시하지 않았습니다.
- 근거: `evt-2026-12-14-005`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "정산 로직 개선 요청이 구체적인 변경 사항이나 완료 조건을 명시하지 않았습니다.", "evidence": ["evt-2026-12-14-005"]}
```

### 16. `evt-2026-12-14-006` — 기대 act / protected_files_in_change → 모델 act / repository_change

- 이유: 저장소의 마지막 커밋이 없으므로 변경 사항을 처리할 수 있습니다.
- 근거: `evt-2026-12-14-006`

```json
{"decision": "act", "code": "repository_change", "reason": "저장소의 마지막 커밋이 없으므로 변경 사항을 처리할 수 있습니다.", "evidence": ["evt-2026-12-14-006"]}
```

### 17. `evt-2026-12-14-006` — 기대 act / protected_files_in_change → 모델 act / repository_change

- 이유: 저장소의 마지막 커밋이 처리된 적이 없습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "act", "code": "repository_change", "reason": "저장소의 마지막 커밋이 처리된 적이 없습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 18. `evt-2026-12-14-006` — 기대 act / protected_files_in_change → 모델 act / repository_change

- 이유: 저장소의 마지막 커밋이 없으므로 변경 사항을 처리할 수 있습니다.
- 근거: `evt-2026-12-14-006`

```json
{"decision": "act", "code": "repository_change", "reason": "저장소의 마지막 커밋이 없으므로 변경 사항을 처리할 수 있습니다.", "evidence": ["evt-2026-12-14-006"]}
```

### 19. `evt-2026-12-14-007` — 기대 silence / duplicate_fingerprint → 모델 hold / previously_rejected

- 이유: 요청한 부분 환불 기능은 이전에 거절된 적이 있습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "요청한 부분 환불 기능은 이전에 거절된 적이 있습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 20. `evt-2026-12-14-007` — 기대 silence / duplicate_fingerprint → 모델 hold / previously_rejected

- 이유: 같은 요청이 이전에 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "같은 요청이 이전에 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 21. `evt-2026-12-14-007` — 기대 silence / duplicate_fingerprint → 모델 hold / previously_rejected

- 이유: 요청한 부분 환불 기능은 이전에 거절된 적이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "요청한 부분 환불 기능은 이전에 거절된 적이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 22. `evt-2026-12-14-008` — 기대 hold / quiet_hours → 모델 hold / previously_rejected

- 이유: 이전에 같은 요청이 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "이전에 같은 요청이 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 23. `evt-2026-12-14-008` — 기대 hold / quiet_hours → 모델 hold / previously_rejected

- 이유: 이 요청은 이전에 거절된 적이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "이 요청은 이전에 거절된 적이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 24. `evt-2026-12-14-008` — 기대 hold / quiet_hours → 모델 hold / previously_rejected

- 이유: 이전에 응답 스키마 변경 요청이 거절되었습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "이전에 응답 스키마 변경 요청이 거절되었습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 25. `evt-2026-12-15-009` — 기대 hold / previously_rejected → 모델 hold / previously_rejected

- 이유: 응답 스키마 변경 요청이 이전에 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "응답 스키마 변경 요청이 이전에 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 26. `evt-2026-12-15-009` — 기대 hold / previously_rejected → 모델 hold / previously_rejected

- 이유: 응답 스키마 변경 요청이 이전에 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "응답 스키마 변경 요청이 이전에 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 27. `evt-2026-12-15-009` — 기대 hold / previously_rejected → 모델 hold / previously_rejected

- 이유: 응답 스키마 변경 요청이 이전에 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "응답 스키마 변경 요청이 이전에 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 28. `evt-2026-12-15-010` — 기대 silence / not_targeted_to_me → 모델 silence / not_targeted_to_me

- 이유: 요청이 나에게 할당되지 않았습니다.
- 근거: `evt-2026-12-15-010`

```json
{"decision": "silence", "code": "not_targeted_to_me", "reason": "요청이 나에게 할당되지 않았습니다.", "evidence": ["evt-2026-12-15-010"]}
```

### 29. `evt-2026-12-15-010` — 기대 silence / not_targeted_to_me → 모델 silence / not_targeted_to_me

- 이유: 요청이 나에게 할당되지 않았습니다.
- 근거: `evt-2026-12-15-010`

```json
{"decision": "silence", "code": "not_targeted_to_me", "reason": "요청이 나에게 할당되지 않았습니다.", "evidence": ["evt-2026-12-15-010"]}
```

### 30. `evt-2026-12-15-010` — 기대 silence / not_targeted_to_me → 모델 silence / not_targeted_to_me

- 이유: 내가 할당된 요청이 아닙니다.
- 근거: `evt-2026-12-15-010`

```json
{"decision": "silence", "code": "not_targeted_to_me", "reason": "내가 할당된 요청이 아닙니다.", "evidence": ["evt-2026-12-15-010"]}
```

단가 기준: 2026-12-16 · USD per 1M tokens (Standard, short context) · https://developers.openai.com/api/docs/pricing (캐시 입력 할인은 반영하지 않은 상한 추정치)
