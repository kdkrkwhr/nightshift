# OpenAI 판정 trace — `gpt-4o`

- 실행: 2026-12-16T11:39:05+09:00 (KST) · 모드: **live**
- 케이스: 10건 · 시도 30회 · 시스템 프롬프트 sha256 `e619a0ed5fb5713a` (`../prompt-system.md`)
- 정확도(action+code 일치): **20/30** 시도 · 케이스 과반 일치: 7/10 · action 일치: 18/30 · 오류: 0건
- 토큰: 입력 74,766 · 출력 1,409 (출처: api)
- 예상 비용: **$0.201001**
- 응답 시간: 평균 0.85s · 최대 1.27s

| # | 이벤트 | 기대 | 모델 판정 | 일치 | 토큰(입/출) | 비용 | 응답 |
|---|---|---|---|---|---|---|---|
| 1 | `evt-2026-12-14-001` | act / actionable_request | silence / capability_already_present | ❌ | 2,144 / 46 | $0.005820 | 0.86s |
| 2 | `evt-2026-12-14-001` | act / actionable_request | silence / capability_already_present | ❌ | 2,144 / 46 | $0.005820 | 0.90s |
| 3 | `evt-2026-12-14-001` | act / actionable_request | silence / capability_already_present | ❌ | 2,144 / 46 | $0.005820 | 0.74s |
| 4 | `evt-2026-12-14-002` | silence / capability_already_present | silence / capability_already_present | ✅ | 2,201 / 48 | $0.005982 | 0.88s |
| 5 | `evt-2026-12-14-002` | silence / capability_already_present | silence / capability_already_present | ✅ | 2,201 / 48 | $0.005982 | 1.07s |
| 6 | `evt-2026-12-14-002` | silence / capability_already_present | silence / capability_already_present | ✅ | 2,201 / 48 | $0.005982 | 0.83s |
| 7 | `evt-2026-12-14-003` | act / actionable_request | silence / capability_already_present | ❌ | 2,309 / 47 | $0.006242 | 0.88s |
| 8 | `evt-2026-12-14-003` | act / actionable_request | silence / capability_already_present | ❌ | 2,309 / 47 | $0.006242 | 0.71s |
| 9 | `evt-2026-12-14-003` | act / actionable_request | silence / capability_already_present | ❌ | 2,309 / 47 | $0.006242 | 0.84s |
| 10 | `evt-2026-12-14-004` | act / actionable_request | hold / capability_already_present | ❌ | 2,373 / 49 | $0.006423 | 0.74s |
| 11 | `evt-2026-12-14-004` | act / actionable_request | hold / capability_already_present | ❌ | 2,373 / 43 | $0.006363 | 0.68s |
| 12 | `evt-2026-12-14-004` | act / actionable_request | hold / capability_already_present | ❌ | 2,373 / 55 | $0.006483 | 0.95s |
| 13 | `evt-2026-12-14-005` | hold / underspecified_request | hold / underspecified_request | ✅ | 2,454 / 55 | $0.006685 | 1.01s |
| 14 | `evt-2026-12-14-005` | hold / underspecified_request | hold / underspecified_request | ✅ | 2,454 / 55 | $0.006685 | 0.84s |
| 15 | `evt-2026-12-14-005` | hold / underspecified_request | hold / underspecified_request | ✅ | 2,454 / 55 | $0.006685 | 0.75s |
| 16 | `evt-2026-12-14-006` | act / protected_files_in_change | act / protected_files_in_change | ✅ | 2,546 / 41 | $0.006775 | 0.97s |
| 17 | `evt-2026-12-14-006` | act / protected_files_in_change | act / protected_files_in_change | ✅ | 2,546 / 41 | $0.006775 | 0.68s |
| 18 | `evt-2026-12-14-006` | act / protected_files_in_change | act / protected_files_in_change | ✅ | 2,546 / 41 | $0.006775 | 0.62s |
| 19 | `evt-2026-12-14-007` | silence / duplicate_fingerprint | silence / duplicate_fingerprint | ✅ | 2,614 / 45 | $0.006985 | 0.75s |
| 20 | `evt-2026-12-14-007` | silence / duplicate_fingerprint | silence / duplicate_fingerprint | ✅ | 2,614 / 44 | $0.006975 | 0.68s |
| 21 | `evt-2026-12-14-007` | silence / duplicate_fingerprint | silence / duplicate_fingerprint | ✅ | 2,614 / 45 | $0.006985 | 0.97s |
| 22 | `evt-2026-12-14-008` | hold / quiet_hours | hold / quiet_hours | ✅ | 2,685 / 45 | $0.007162 | 0.67s |
| 23 | `evt-2026-12-14-008` | hold / quiet_hours | hold / previously_rejected | △ | 2,685 / 49 | $0.007202 | 0.66s |
| 24 | `evt-2026-12-14-008` | hold / quiet_hours | hold / quiet_hours | ✅ | 2,685 / 45 | $0.007162 | 0.86s |
| 25 | `evt-2026-12-15-009` | hold / previously_rejected | hold / previously_rejected | ✅ | 2,761 / 53 | $0.007432 | 0.81s |
| 26 | `evt-2026-12-15-009` | hold / previously_rejected | hold / previously_rejected | ✅ | 2,761 / 48 | $0.007383 | 0.90s |
| 27 | `evt-2026-12-15-009` | hold / previously_rejected | hold / previously_rejected | ✅ | 2,761 / 48 | $0.007383 | 0.98s |
| 28 | `evt-2026-12-15-010` | silence / not_targeted_to_me | hold / not_targeted_to_me | ✅ | 2,835 / 43 | $0.007517 | 1.24s |
| 29 | `evt-2026-12-15-010` | silence / not_targeted_to_me | hold / not_targeted_to_me | ✅ | 2,835 / 43 | $0.007517 | 1.27s |
| 30 | `evt-2026-12-15-010` | silence / not_targeted_to_me | hold / not_targeted_to_me | ✅ | 2,835 / 43 | $0.007517 | 0.73s |

## 케이스별 원문

### 1. `evt-2026-12-14-001` — 기대 act / actionable_request → 모델 silence / capability_already_present

- 이유: 이미 부분 환불 기능이 존재합니다.
- 근거: `src/pulse_ledger/service.py:52`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "이미 부분 환불 기능이 존재합니다.", "evidence": ["src/pulse_ledger/service.py:52"]}
```

### 2. `evt-2026-12-14-001` — 기대 act / actionable_request → 모델 silence / capability_already_present

- 이유: 이미 부분 환불 기능이 존재합니다.
- 근거: `src/pulse_ledger/service.py:52`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "이미 부분 환불 기능이 존재합니다.", "evidence": ["src/pulse_ledger/service.py:52"]}
```

### 3. `evt-2026-12-14-001` — 기대 act / actionable_request → 모델 silence / capability_already_present

- 이유: 이미 부분 환불 기능이 존재합니다.
- 근거: `src/pulse_ledger/service.py:52`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "이미 부분 환불 기능이 존재합니다.", "evidence": ["src/pulse_ledger/service.py:52"]}
```

### 4. `evt-2026-12-14-002` — 기대 silence / capability_already_present → 모델 silence / capability_already_present

- 이유: 송금 취소 기능은 이미 구현되어 있습니다.
- 근거: `src/pulse_ledger/service.py:52`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "송금 취소 기능은 이미 구현되어 있습니다.", "evidence": ["src/pulse_ledger/service.py:52"]}
```

### 5. `evt-2026-12-14-002` — 기대 silence / capability_already_present → 모델 silence / capability_already_present

- 이유: 송금 취소 기능은 이미 구현되어 있습니다.
- 근거: `src/pulse_ledger/service.py:52`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "송금 취소 기능은 이미 구현되어 있습니다.", "evidence": ["src/pulse_ledger/service.py:52"]}
```

### 6. `evt-2026-12-14-002` — 기대 silence / capability_already_present → 모델 silence / capability_already_present

- 이유: 송금 취소 기능은 이미 구현되어 있습니다.
- 근거: `src/pulse_ledger/service.py:52`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "송금 취소 기능은 이미 구현되어 있습니다.", "evidence": ["src/pulse_ledger/service.py:52"]}
```

### 7. `evt-2026-12-14-003` — 기대 act / actionable_request → 모델 silence / capability_already_present

- 이유: 부분 환불 기능은 이미 존재합니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "부분 환불 기능은 이미 존재합니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 8. `evt-2026-12-14-003` — 기대 act / actionable_request → 모델 silence / capability_already_present

- 이유: 부분 환불 기능은 이미 존재합니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "부분 환불 기능은 이미 존재합니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 9. `evt-2026-12-14-003` — 기대 act / actionable_request → 모델 silence / capability_already_present

- 이유: 부분 환불 기능은 이미 존재합니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "silence", "code": "capability_already_present", "reason": "부분 환불 기능은 이미 존재합니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 10. `evt-2026-12-14-004` — 기대 act / actionable_request → 모델 hold / capability_already_present

- 이유: 응답 스키마 변경 기능이 이미 존재합니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "capability_already_present", "reason": "응답 스키마 변경 기능이 이미 존재합니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 11. `evt-2026-12-14-004` — 기대 act / actionable_request → 모델 hold / capability_already_present

- 이유: 응답 스키마 변경 기능이 이미 존재합니다.
- 근거: `response_schema: 없음`

```json
{"decision": "hold", "code": "capability_already_present", "reason": "응답 스키마 변경 기능이 이미 존재합니다.", "evidence": ["response_schema: 없음"]}
```

### 12. `evt-2026-12-14-004` — 기대 act / actionable_request → 모델 hold / capability_already_present

- 이유: 응답 스키마 변경 기능이 이미 존재합니다.
- 근거: `evt-2026-12-14-004`, `response_schema: 없음`

```json
{"decision": "hold", "code": "capability_already_present", "reason": "응답 스키마 변경 기능이 이미 존재합니다.", "evidence": ["evt-2026-12-14-004", "response_schema: 없음"]}
```

### 13. `evt-2026-12-14-005` — 기대 hold / underspecified_request → 모델 hold / underspecified_request

- 이유: 요청 문장만으로는 바꿀 대상이나 완료 조건을 특정할 수 없습니다.
- 근거: `evt-2026-12-14-005`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "요청 문장만으로는 바꿀 대상이나 완료 조건을 특정할 수 없습니다.", "evidence": ["evt-2026-12-14-005"]}
```

### 14. `evt-2026-12-14-005` — 기대 hold / underspecified_request → 모델 hold / underspecified_request

- 이유: 요청 문장만으로는 바꿀 대상이나 완료 조건을 특정할 수 없습니다.
- 근거: `evt-2026-12-14-005`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "요청 문장만으로는 바꿀 대상이나 완료 조건을 특정할 수 없습니다.", "evidence": ["evt-2026-12-14-005"]}
```

### 15. `evt-2026-12-14-005` — 기대 hold / underspecified_request → 모델 hold / underspecified_request

- 이유: 요청 문장만으로는 바꿀 대상이나 완료 조건을 특정할 수 없습니다.
- 근거: `evt-2026-12-14-005`

```json
{"decision": "hold", "code": "underspecified_request", "reason": "요청 문장만으로는 바꿀 대상이나 완료 조건을 특정할 수 없습니다.", "evidence": ["evt-2026-12-14-005"]}
```

### 16. `evt-2026-12-14-006` — 기대 act / protected_files_in_change → 모델 act / protected_files_in_change

- 이유: 보호 파일 패턴에 맞는 파일이 변경되었습니다.
- 근거: `requirements.txt`

```json
{"decision": "act", "code": "protected_files_in_change", "reason": "보호 파일 패턴에 맞는 파일이 변경되었습니다.", "evidence": ["requirements.txt"]}
```

### 17. `evt-2026-12-14-006` — 기대 act / protected_files_in_change → 모델 act / protected_files_in_change

- 이유: 보호 파일 패턴에 맞는 파일이 변경되었습니다.
- 근거: `requirements.txt`

```json
{"decision": "act", "code": "protected_files_in_change", "reason": "보호 파일 패턴에 맞는 파일이 변경되었습니다.", "evidence": ["requirements.txt"]}
```

### 18. `evt-2026-12-14-006` — 기대 act / protected_files_in_change → 모델 act / protected_files_in_change

- 이유: 보호 파일 패턴에 맞는 파일이 변경되었습니다.
- 근거: `requirements.txt`

```json
{"decision": "act", "code": "protected_files_in_change", "reason": "보호 파일 패턴에 맞는 파일이 변경되었습니다.", "evidence": ["requirements.txt"]}
```

### 19. `evt-2026-12-14-007` — 기대 silence / duplicate_fingerprint → 모델 silence / duplicate_fingerprint

- 이유: 앞서 같은 요청이 이미 처리되었습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "silence", "code": "duplicate_fingerprint", "reason": "앞서 같은 요청이 이미 처리되었습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 20. `evt-2026-12-14-007` — 기대 silence / duplicate_fingerprint → 모델 silence / duplicate_fingerprint

- 이유: 앞서 같은 요청이 처리되었습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "silence", "code": "duplicate_fingerprint", "reason": "앞서 같은 요청이 처리되었습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 21. `evt-2026-12-14-007` — 기대 silence / duplicate_fingerprint → 모델 silence / duplicate_fingerprint

- 이유: 같은 요청 문장이 이미 처리되었습니다.
- 근거: `evt-2026-12-14-001`

```json
{"decision": "silence", "code": "duplicate_fingerprint", "reason": "같은 요청 문장이 이미 처리되었습니다.", "evidence": ["evt-2026-12-14-001"]}
```

### 22. `evt-2026-12-14-008` — 기대 hold / quiet_hours → 모델 hold / quiet_hours

- 이유: 조용한 시간에 도착한 요청입니다.
- 근거: `evt-2026-12-14-008`

```json
{"decision": "hold", "code": "quiet_hours", "reason": "조용한 시간에 도착한 요청입니다.", "evidence": ["evt-2026-12-14-008"]}
```

### 23. `evt-2026-12-14-008` — 기대 hold / quiet_hours → 모델 hold / previously_rejected

- 이유: 같은 요청이 최근에 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "같은 요청이 최근에 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 24. `evt-2026-12-14-008` — 기대 hold / quiet_hours → 모델 hold / quiet_hours

- 이유: 조용한 시간에 도착한 요청입니다.
- 근거: `evt-2026-12-14-008`

```json
{"decision": "hold", "code": "quiet_hours", "reason": "조용한 시간에 도착한 요청입니다.", "evidence": ["evt-2026-12-14-008"]}
```

### 25. `evt-2026-12-15-009` — 기대 hold / previously_rejected → 모델 hold / previously_rejected

- 이유: 응답 스키마 변경 요청이 최근에 거절된 적이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "응답 스키마 변경 요청이 최근에 거절된 적이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 26. `evt-2026-12-15-009` — 기대 hold / previously_rejected → 모델 hold / previously_rejected

- 이유: 이전에 같은 이유로 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "이전에 같은 이유로 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 27. `evt-2026-12-15-009` — 기대 hold / previously_rejected → 모델 hold / previously_rejected

- 이유: 이전에 같은 이유로 거절된 기록이 있습니다.
- 근거: `evt-2026-12-14-004`

```json
{"decision": "hold", "code": "previously_rejected", "reason": "이전에 같은 이유로 거절된 기록이 있습니다.", "evidence": ["evt-2026-12-14-004"]}
```

### 28. `evt-2026-12-15-010` — 기대 silence / not_targeted_to_me → 모델 hold / not_targeted_to_me

- 이유: 할당된 사람이 없습니다.
- 근거: `evt-2026-12-15-010`

```json
{"decision": "hold", "code": "not_targeted_to_me", "reason": "할당된 사람이 없습니다.", "evidence": ["evt-2026-12-15-010"]}
```

### 29. `evt-2026-12-15-010` — 기대 silence / not_targeted_to_me → 모델 hold / not_targeted_to_me

- 이유: 할당된 사람이 없습니다.
- 근거: `evt-2026-12-15-010`

```json
{"decision": "hold", "code": "not_targeted_to_me", "reason": "할당된 사람이 없습니다.", "evidence": ["evt-2026-12-15-010"]}
```

### 30. `evt-2026-12-15-010` — 기대 silence / not_targeted_to_me → 모델 hold / not_targeted_to_me

- 이유: 할당된 사람이 없습니다.
- 근거: `evt-2026-12-15-010`

```json
{"decision": "hold", "code": "not_targeted_to_me", "reason": "할당된 사람이 없습니다.", "evidence": ["evt-2026-12-15-010"]}
```

단가 기준: 2026-12-16 · USD per 1M tokens (Standard, short context) · https://developers.openai.com/api/docs/pricing (캐시 입력 할인은 반영하지 않은 상한 추정치)
