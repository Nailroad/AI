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

## 로컬 실행

`.env.example`을 `.env`로 복사해 값을 채웁니다. `.env`는 커밋하지 않습니다.

| 환경변수 | 설명 |
| --- | --- |
| `DB_URL` | 분류 기준을 읽을 PostgreSQL 주소 |
| `DB_USERNAME` | PostgreSQL 사용자 이름 |
| `DB_PASSWORD` | PostgreSQL 비밀번호 |
| `AWS_REGION` | 이미지 S3 버킷 리전 |
| `S3_BUCKET` | 이미지 S3 버킷 이름 |
| `VISION_API_KEY` | Vision API 키 |

서버 실행 방법은 초기 세팅 작업에서 추가합니다.
