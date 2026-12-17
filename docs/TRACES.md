# 실행 기록 모음 (자동 생성)

- 총 실행: **9건**
- 상태 분포: escalated 1, executed 2, held 3, rejected 1, silent 2
- 각 실행의 상세 trace 는 `runs/<run_id>/trace.md` 와 `trace.json` 에 있습니다.
- 이 파일은 `nightshift report` 가 `runs/*/trace.json` 에서 다시 만듭니다.

| 이벤트 | 실행 | 결과 | 게이트 | 검증 | 승인 | 반영 | 요약 |
|---|---|---|---|---|---|---|---|
| evt-2026-12-14-001 | run-20261217-093936-001 | **executed** | act / actionable_request | PASS 100 | approve | 3 | 검증 PASS 스펙을 저장소 specs/ 에 적용하고 Agent Hub 보드에 카드를 만들었습니다. PR 은 dry-run 초안만 생성했습니다. |
| evt-2026-12-14-002 | run-20261217-093940-002 | **silent** | silence / capability_already_present | — | — | 0 | 요청한 기능(cancel_transfer)이 이미 저장소에 구현되어 있습니다: `src/pulse_ledger/service.py:52`. 새 작업을 만들지 않고… |
| evt-2026-12-14-003 | run-20261217-093941-003 | **executed** | act / actionable_request | PASS 100 | approve | 3 | 정정 사항(부분 환불 금액 필수, v2 라우터 분리)을 반영한 스펙 v2 를 적용했습니다. 1차 검증 실패를 검증기 근거로 고쳐 PASS 받았습니다. |
| evt-2026-12-14-004 | run-20261217-093944-004 | **rejected** | act / actionable_request | PASS 100 | reject | 0 | 동료가 보낸 스펙 초안을 검토하고 승인을 요청했지만, 사람이 거절해 반영하지 않았습니다. v1 응답 필드 동결 규칙과 충돌합니다. |
| evt-2026-12-14-005 | run-20261217-093947-005 | **held** | hold / underspecified_request | — | — | 0 | 요청이 '정산 로직 개선'으로만 적혀 있어 바꿀 대상과 완료 조건을 특정할 수 없습니다. 추측으로 스펙을 만들지 않았습니다. |
| evt-2026-12-14-006 | run-20261217-093948-006 | **escalated** | act / protected_files_in_change | PASS 100 | — | 0 | 커밋 bff46a1 이 requirements.txt 를 바꿨습니다. lock 은 손으로 고치지 않고 `uv lock` 으로 재생성하는 스펙을 만들어 검증까지 마… |
| evt-2026-12-14-007 | run-20261217-093950-007 | **silent** | silence / duplicate_fingerprint | — | — | 0 | 같은 작업 지문(fingerprint a858ad16711b3b19)이 이미 처리되었습니다 (run run-20261217-093936-001, 결과 execut… |
| evt-2026-12-14-008 | run-20261217-093951-008 | **held** | hold / quiet_hours | — | — | 0 | 도착 시각이 사용자의 조용한 시간(22:00–08:00) 안입니다. 알림을 만들지 않고 다음 근무 시간 대기열로 넘깁니다. |
| evt-2026-12-15-009 | run-20261217-093952-009 | **held** | hold / previously_rejected | — | — | 0 | '응답 스키마' 유형은 사용자가 2026-12-17 에 거절한 기록이 있습니다 (run run-20261217-093944-004): "v1 응답 스키마는 유지합… |
