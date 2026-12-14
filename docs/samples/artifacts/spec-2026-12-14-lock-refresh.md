# Task Specification: refresh the dependency lock without hand edits

> nightshift · specforge 검증 루프 · target: pulse-ledger · generated: 2026-12-14
>
> 이 문서는 저장소 원문과 specforge 스캔 결과에 근거합니다. 각 주장은 `path:line` 근거 또는
> 가정 항목 중 하나로만 표기합니다.

## 1. 목표 (Objective)

`requirements.txt` 변경에 맞춰 lock 을 도구로 재생성한다. lock 파일은 손으로 수정하지 않고 `uv lock` 으로만 갱신하며, 재생성 후 `python -m pytest -q` 가 통과해야 한다.


**정렬된 목표:** 공개 API 호환성을 지킨다 — v1 응답 필드는 RFC 없이 바꾸지 않는다 — 이 작업이 그 목표와 맞는지 먼저 확인합니다.

요청 원문: "requirements.txt 가 바뀌었는데 uv.lock 은 그대로입니다. lock 재생성하고 이번 주 배포에 포함해 주세요." — 표에 적힌 파일 밖은 수정하지 않는다.

**Non-goals**

- 의존성 버전 업그레이드
- 배포 실행
- CI 파이프라인 변경

## 2. 근거 (Evidence Ledger)

| # | 주장 | 근거 | 신뢰도 |
|---|---|---|---|
| E1 | requirements.txt 는 테스트 도구만 고정한다 | `requirements.txt:2` | high |
| E2 | lock 재생성은 패키지 도구로만 한다 | `AGENTS.md` | high |
| E3 | 검증 명령은 pytest 다 | `pyproject.toml` | high |

## 3. 가정과 미확인 (Assumptions)

| ID | 가정 | 안전한 이유 | 반증 방법 |
|---|---|---|---|
| A1 | 이번 커밋은 requirements.txt 만 바꿨고 코드 변경은 없다. | 이벤트 payload 의 files_changed 는 requirements.txt 하나이고 lock 은 그대로다. | `git show --stat` 으로 변경 파일 확인 |
| A2 | lock 재생성은 사람이 실행해도 결과가 같다. | `uv lock` 은 manifest 를 입력으로 결정적으로 동작한다. | 재생성 후 `git diff --stat` 이 lock 파일만 바꾸는지 확인 |

**Open questions**

- [ ] lock 재생성 커밋을 이번 배포에 포함할지 — 권고: 배포와 분리해 lock 커밋을 먼저 올린다. 되돌리기가 쉽다.

## 4. 범위 (Scope)

### In scope

- `uv lock` 으로 lock 재생성
- 재생성 결과 검증

### Out of scope

- 배포 승인과 실행
- `requirements.txt` 의 손편집
- 런타임 코드 변경

## 5. 변경 대상 파일 (Target Files)

| 파일 | 동작 | 목적 |
|---|---|---|
| ` | r | e | q | u | i | r | e | m | e | n | t | s | . | t | x | t | ` |   | | |   | R | E | A | D | - | O | N | L | Y |   | | |   | 변 | 경 |   | 내 | 용 |   | 확 | 인 | 용 | , |   | 손 | 편 | 집 |   | 금 | 지 |
| ` | u | v | . | l | o | c | k | ` |   | | |   | R | E | A | D | - | O | N | L | Y |   | | |   | r | e | a | d | - | o | n | l | y | , |   | ` | u | v |   | l | o | c | k | ` |   | 으 | 로 | 만 |   | 재 | 생 | 성 |

표에 없는 파일은 수정 범위 밖입니다.

## 6. 구현 단계 (Implementation Steps)

### Step 1 — Regenerate the lock with the package tool

- **Files:** `uv.lock` (읽기 전용, 도구로만 재생성)
- **Change:** 저장소 루트에서 `uv lock` 을 실행해 lock 을 재생성한다. lock 파일 내용을 직접 고치지 않는다.
- **Why:** A1, A2
- **Verify:** `git status --porcelain` 출력에서 lock 파일만 바뀌었는지 확인한다 (직접 수정 금지).
### Step 2 — Verify the suite still passes

- **Files:** `tests/test_service.py`
- **Change:** 재생성 후 테스트를 실행해 회귀가 없는지 확인한다. 테스트 파일은 읽기 전용이다.
- **Why:** 완료 기준
- **Verify:** `python -m pytest -q` 가 exit 0 이다.

## 7. 가드레일 (Guardrails)

- Never hand-edit dependency lockfiles. Regenerate them with the project's package manager instead.
- Treat binary and generated assets as read-only unless the task explicitly targets them.
- Prefer additive changes; do not delete or rewrite files outside the task's stated scope.
- lock 파일과 requirements.txt 직접 수정은 금지, 도구로만 재생성

## 8. 검증 (Verification)

### Commands

```bash
python -m unittest discover -s tests -v
python -m pytest -q
```

### Expected result

- `python -m pytest -q` 가 exit 0 이다.

## 9. 완료 기준 (Done Criteria)

- [ ] `git status --porcelain` 출력에서 lock 파일만 바뀌었는지 확인한다.
- [ ] `python -m pytest -q` 가 exit 0 이다.
- [ ] lock 재생성은 `uv lock` 실행 기록으로만 이루어졌다.

## 10. 롤백 (Rollback)

lock 커밋을 revert 한다. 런타임 코드 변경이 없어 되돌리기 비용이 낮다.

## 11. 인계 메모 (Handoff Notes)

- 표에 없는 파일은 건드리지 않는다.
- 검증 명령은 저장소 루트에서 실행한다.
