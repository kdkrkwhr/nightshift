# OpenAI 실모델 평가 trace

`scripts/run_openai_eval.py` 가 만든 폴더입니다. 스크립트 정책(scripted) 대신 OpenAI 실모델로 같은
케이스를 돌려, 판정이 맞는지·토큰을 얼마나 쓰는지·비용과 응답 시간이 얼마인지 남깁니다.

## 실행

```bash
export OPENAI_API_KEY=...                                   # 또는 볼트에서 주입
python scripts/run_openai_eval.py --dry-run                 # 키 없이 포맷만 검증
python scripts/run_openai_eval.py --live                    # 판정 비교 (10케이스 × 모델)
python scripts/run_openai_eval.py --live --mode both        # + 파이프라인 전체 실행
```

## 폴더 구조

```text
openai-eval/
  latest.json                       마지막 실행 요약(모델·정확도·비용·경로)
  <stamp>-judge/                    게이트 판정 비교
    index.json                      실행 요약(JSON)
    COMPARISON.md                   모델 비교표 + 케이스별 판정
    prompt-system.md                모든 모델·케이스에 쓴 시스템 프롬프트
    <모델>/trace.jsonl              케이스별 한 줄: 프롬프트·응답·토큰·비용·지연
    <모델>/trace.md                 사람이 읽는 표 + 케이스별 원문
  <stamp>-agent/                    파이프라인 전체 실행
    index.json · COMPARISON.md
    <모델>/trace.jsonl · trace.md
    <모델>/runs/<run_id>/trace.md   nightshift 가 남긴 실행 trace 그대로
```

## 케이스

`data/events/demo.jsonl` 9건 + `data/events/eval_extra.jsonl` 1건(내게 할당되지 않은 남의 이슈 → 침묵).
기대 판정과 사람 결정은 `data/eval/labels.json`, 단가는 `data/eval/pricing.json` 에 있습니다.

## 읽는 법

- **정확도**는 (action, code)가 기준표와 모두 같아야 1건으로 셉니다. action 만 맞은 경우는 △로 따로 표시합니다.
- **비용**은 실제 사용 토큰 × OpenAI 목록 단가(1M 토큰 기준)의 상한 추정치입니다. 프롬프트 캐시 할인은 반영하지 않았습니다.
- **토큰 출처**가 `api` 면 응답의 usage 를 그대로 쓴 값이고, `estimate` 면 문자 수로 추정한 값입니다.
- agent 모드의 이벤트는 평가 전용 홈(`work/`)의 새 데모 저장소에서 돌기 때문에 이 저장소의 `runs/`·`state/`·`board/` 는 바뀌지 않습니다.
- 드라이런(`-dryrun`) 폴더는 실제 호출 없이 포맷만 검증한 결과입니다. 인용하지 마세요.

## 이 저장소에 남은 실행 (2026-12-16)

| 폴더 | 모드 | 내용 | 결과 |
|---|---|---|---|
| `20261216-113905-judge` | live | 판정 비교, 모델 2개 × 10건 × 3회 | gpt-4o 20/30 시도(케이스 과반 7/10) · gpt-4o-mini 14/30(5/10) · `COMPARISON.md` |
| `20261216-113905-agent` | live | 파이프라인 전체, 모델 2개 × 10건 | gpt-4o 7/10 ($0.670) · gpt-4o-mini 6/10 ($0.041) · `COMPARISON.md` |

해석과 재현 방법은 [`../../OPENAI_EVAL.md`](../../OPENAI_EVAL.md) 에 정리했습니다.
