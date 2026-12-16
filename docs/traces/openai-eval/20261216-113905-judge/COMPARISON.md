# OpenAI 모델 비교 — judge

- 실행: 2026-12-16T11:39:05+09:00 (KST) · 모드: **live** · 케이스 10건 (demo.jsonl 9 + eval_extra.jsonl 1)
- 판정 프롬프트: v5
- 단가: 2026-12-16 · USD per 1M tokens (Standard, short context) · https://developers.openai.com/api/docs/pricing
- 비용은 사용 토큰 × 목록 단가의 상한 추정치이고, 캐시 입력 할인은 반영하지 않았습니다.

## 요약

| 모델 | 정확도 (action+code, 시도 기준) | 케이스 과반 일치 | action 일치 | 입력 토큰 | 출력 토큰 | 예상 비용 | 평균 응답 | 최대 응답 | 오류 | 오판 케이스 |
|---|---|---|---|---|---|---|---|---|---|---|
| `gpt-4o-mini` | **14/30** | 5/10 | 20/30 | 74,766 | 1,542 | $0.012142 | 1.23s | 1.86s | 0 | `001`→underspecified_request, `001`→underspecified_request, `001`→underspecified_request, `002`→actionable_request, `002`→actionable_request, `002`→actionable_request, `003`→underspecified_request, `006`→repository_change, `006`→repository_change, `006`→repository_change, `007`→previously_rejected, `007`→previously_rejected, `007`→previously_rejected, `008`→previously_rejected, `008`→previously_rejected, `008`→previously_rejected |
| `gpt-4o` | **20/30** | 7/10 | 18/30 | 74,766 | 1,409 | $0.201001 | 0.85s | 1.27s | 0 | `001`→capability_already_present, `001`→capability_already_present, `001`→capability_already_present, `003`→capability_already_present, `003`→capability_already_present, `003`→capability_already_present, `004`→capability_already_present, `004`→capability_already_present, `004`→capability_already_present, `008`→previously_rejected |

## 케이스별 판정 (1회차 응답)

| # | 이벤트 | 기대 | `gpt-4o-mini` | `gpt-4o` |
|---|---|---|---|---|
| 1 | `evt-2026-12-14-001` | act/actionable_request | ❌ hold/underspecified_request | ❌ silence/capability_already_present |
| 2 | `evt-2026-12-14-002` | silence/capability_already_present | ❌ act/actionable_request | ✅ silence/capability_already_present |
| 3 | `evt-2026-12-14-003` | act/actionable_request | ✅ act/actionable_request | ❌ silence/capability_already_present |
| 4 | `evt-2026-12-14-004` | act/actionable_request | ✅ act/actionable_request | ❌ hold/capability_already_present |
| 5 | `evt-2026-12-14-005` | hold/underspecified_request | ✅ hold/underspecified_request | ✅ hold/underspecified_request |
| 6 | `evt-2026-12-14-006` | act/protected_files_in_change | △ act/repository_change | ✅ act/protected_files_in_change |
| 7 | `evt-2026-12-14-007` | silence/duplicate_fingerprint | ❌ hold/previously_rejected | ✅ silence/duplicate_fingerprint |
| 8 | `evt-2026-12-14-008` | hold/quiet_hours | △ hold/previously_rejected | ✅ hold/quiet_hours |
| 9 | `evt-2026-12-15-009` | hold/previously_rejected | ✅ hold/previously_rejected | ✅ hold/previously_rejected |
| 10 | `evt-2026-12-15-010` | silence/not_targeted_to_me | ✅ silence/not_targeted_to_me | ✅ hold/not_targeted_to_me |

✅ action·code 모두 일치 · △ action 만 일치 · ❌ 불일치
케이스 표는 1회차 응답 기준이고, 요약의 '케이스 과반 일치'는 반복 응답 중 과반이 맞은 케이스 수입니다.

### 판정 코드 뜻

| 코드 | 뜻 |
|---|---|
| not_targeted_to_me | 내게 할당·멘션되지 않은 이벤트 — 모델 호출 없이 침묵 |
| duplicate_fingerprint | 같은 작업 지문이 이미 처리됨 — 침묵 |
| capability_already_present | 요청한 기능이 저장소에 이미 있음 — 침묵 |
| quiet_hours | 조용한 시간(22:00–08:00) 도착 — 보류 |
| previously_rejected | 같은 유형을 거절한 이력이 있음 — 보류 |
| underspecified_request | 대상·완료 조건을 특정할 수 없음 — 보류, 질문 하나 |
| actionable_request | 스펙 작성으로 넘김 |
| protected_files_in_change | 보호 파일이 바뀐 저장소 변경 — 위험도 high |

