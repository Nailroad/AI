# Nailroad AI

## 서비스 소개

네일로드는 원하는 네일 디자인을 찾고, 네일샵에 견적을 요청해 시술을 예약하는 서비스입니다.

이 레포는 사장님이 올린 네일 디자인 이미지를 분류 기준에 따라 자동으로 분류하는 AI 서버입니다. 디자인마다 스타일·쉐입·컬러·해시태그를 하나 이상 골라 BE에 돌려줍니다.

## 분류 흐름

1. 이미지 전처리
2. Vision API 1차 분석: DB의 분류 기준(`filter_option`, `filter_rule`)으로 프롬프트를 만들어 후보를 고릅니다.
3. 추가 검증이 필요하면 유사 이미지와 반례 이미지를 벡터 검색(PostgreSQL + pgvector)으로 찾아 Vision API로 2차 비교 분석합니다.
4. 분류 결과 검증: 카테고리마다 하나 이상인지, 허용된 항목인지 확인합니다.
5. 최종 분류 결과를 BE에 반환합니다.

분류 항목과 판정 기준은 BE 레포의 `scripts/migrations/2026-12-19_design_filter_option.sql`로 DB에 들어가며, 이 서버는 읽기만 합니다.

## 기술 스택

- Python 3.12
- FastAPI · Uvicorn
- OpenAI Responses API (structured outputs)
- PostgreSQL (psycopg)
- AWS S3 (boto3) · Pillow

## 구조

| 파일 | 역할 |
| --- | --- |
| `app/main.py` | API (`POST /classify`, `GET /health`) |
| `app/classifier.py` | 분류 흐름: 기준 읽기 → 전처리 → Vision 분석 → 검증, 틀리면 재요청 |
| `app/criteria.py` | DB에서 노출 중인 필터 항목과 판정 기준 읽기 |
| `app/prompt.py` | 분류 기준으로 지시문과 응답 형식(JSON Schema) 만들기 |
| `app/images.py` | S3 이미지 읽기, 방향 보정·크기 조정·JPEG 변환 |
| `app/vision.py` | OpenAI Responses API 호출 |
| `app/validator.py` | 카테고리마다 1개 이상, 컬러 1개, 허용된 코드인지 검사 |

## 로컬 실행

`.env.example`을 `.env`로 복사해 값을 채웁니다. `.env`는 커밋하지 않습니다.

| 환경변수 | 설명 |
| --- | --- |
| `DB_URL` | 분류 기준을 읽을 PostgreSQL 주소 (예: `postgresql://localhost:5432/nailroad`) |
| `DB_USERNAME` | PostgreSQL 사용자 이름 |
| `DB_PASSWORD` | PostgreSQL 비밀번호 |
| `AWS_REGION` | 이미지 S3 버킷 리전 |
| `S3_BUCKET` | 이미지 S3 버킷 이름 |
| `OPENAI_API_KEY` | OpenAI API 키 |
| `VISION_MODEL` | 분류에 쓸 모델 (기본값 `gpt-6-luna`) |
| `VISION_REASONING_EFFORT` | 추론 강도 (기본값 `medium`) |
| `VISION_MAX_ATTEMPTS` | 재요청을 포함한 최대 시도 횟수 (기본값 3) |
| `IMAGE_MAX_SIDE` | 전처리 후 이미지 긴 변 최대 길이 (기본값 1536) |

```bash
python -m venv .venv
.venv/Scripts/activate        # macOS·Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

API 문서는 `http://localhost:8000/docs`에서 볼 수 있습니다.

## 테스트

```bash
pytest
```

테스트는 DB, S3, OpenAI를 호출하지 않습니다. `develop`이나 `main`으로 PR을 올리면 GitHub Actions(`.github/workflows/ci.yml`)가 같은 테스트를 실행합니다.

## 배포

`main`에 푸시하면 CD(`.github/workflows/cd.yml`)가 테스트 → 이미지 빌드 → Amazon ECR 게시 → EC2의 `ai` 컨테이너 교체 순서로 진행합니다.

- 컨테이너 구성은 BE 레포의 `compose-prod.yaml`에 `ai` 프로필로 정의합니다. BE 배포는 이 컨테이너를 건드리지 않습니다.
- 서버에서는 `scripts/deploy-ai.sh`가 BE 배포와 같은 잠금 파일(`.deploy.lock`)을 잡고 `ai`만 교체합니다. 헬스체크가 통과하면 이미지 주소를 서버 `.env`의 `AI_IMAGE`에 저장하고, 실패하면 이전 이미지로 되돌립니다.
- 필요한 환경변수가 빠지면 서버가 시작되지 않아 배포가 실패합니다.
- 외부 포트는 열지 않습니다. BE가 같은 compose 네트워크에서 `http://ai:8000`으로 호출합니다.

로컬에서 이미지 확인:

```bash
docker build -t nailroad-ai:local .
docker run --rm -p 8000:8000 --env-file .env nailroad-ai:local
```
