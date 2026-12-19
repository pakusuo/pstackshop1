# 쇼핑몰 도메인과 아키텍처 설계

이 문서는 설계안이다. 코드는 아직 없다. 각 결정은 두 가지 형태를 비교한 뒤 하나를 고른 결과이고, 고르지 않은 쪽과 그 이유를 함께 적는다.

적용 원칙은 Model the Domain, Boundary Discipline, Type System Discipline, Make Operations Idempotent이다.

## 1. 전체 구조

브라우저는 web 한 곳만 호출한다. Next.js가 `/api/*` 요청을 api 컨테이너로 넘긴다(rewrite). 그래서 브라우저 입장에서 출처가 하나이고, 쿠키는 first-party이며 CORS 설정이 필요 없다.

| 경로 | 호출 주체 | 대상 |
| --- | --- | --- |
| 브라우저 → `https://shop/api/...` | 클라이언트 컴포넌트 | Next rewrite → `http://api:8000/...` |
| Next 서버 → `http://api:8000/...` | 서버 컴포넌트, `proxy.ts` | 들어온 요청의 쿠키를 그대로 전달 |
| 브라우저 → `http://minio:9000/...` | 이미지 업로드 | presigned POST, api를 거치지 않음 |

비교한 대안은 api를 `api.shop` 서브도메인으로 분리하고 CORS에 credentials를 허용하는 방식이다. 이 방식은 쿠키 도메인, CORS preflight, SameSite 판정이 모두 늘어난다. 그래서 고르지 않았다.

### api 모듈 구조

계층별 폴더(`routers/`, `services/`, `models/`)가 아니라 기능별 폴더로 나눈다. 한 기능의 상태와 규칙이 한 폴더에 모여 있어야 소유자가 하나가 된다.

```
apps/api/app/
  core/      money.py, ids.py, errors.py         순수 타입. 프레임워크 import 없음
  infra/     db.py, redis.py, s3.py, security.py  외부 시스템 어댑터
  auth/      router.py, schemas.py, service.py, tokens.py
  catalog/   router.py, schemas.py, service.py, models.py, cache.py, images.py
  cart/      router.py, schemas.py, service.py, models.py, pricing.py
  orders/    router.py, schemas.py, service.py, models.py, state.py
  main.py    라우터 등록, 미들웨어
```

- `pricing.py`와 `state.py`는 순수 함수만 가진다. FastAPI와 SQLAlchemy를 import하지 않는다. 단위 테스트에 DB가 필요 없다.
- 별도 repository 계층은 두지 않는다. `AsyncSession`이 이미 repository 역할을 한다. 서비스 함수가 세션을 인자로 받는다.
- `schemas.py`는 API 경계 모델(Pydantic)이고 `models.py`는 테이블(SQLAlchemy)이다. 둘을 섞지 않는다. 라우터는 ORM 객체를 그대로 반환하지 않는다.

## 2. 핵심 타입

### 금액

`Won`은 원 단위 정수다. 소수점이 없는 통화라 float와 Decimal을 쓰지 않는다.

- Python에서는 `Won = Annotated[int, Field(ge=0, le=10**12)]`이다. 경계 스키마는 모두 이 타입을 쓴다.
- DB 컬럼은 `BIGINT`이고 `CHECK (col >= 0)`이 붙는다.
- TS에서는 생성된 타입이 `number`가 된다. 10^12는 `Number.MAX_SAFE_INTEGER`(약 9×10^15)보다 작아서 정밀도 손실이 없다.
- 합계는 항상 서버가 계산한다. 클라이언트가 보낸 금액은 받지 않는다.
- 표시는 `Intl.NumberFormat("ko-KR", { style: "currency", currency: "KRW" })` 한 곳에서만 한다.

### 식별자

모든 엔티티의 PK는 UUIDv7이다. 시간순으로 정렬되어 B-tree 삽입이 효율적이고, 주문 번호를 순서대로 추측할 수 없다. Python 3.13 표준 라이브러리와 Postgres 17에는 UUIDv7 생성 함수가 없다. 그래서 api에서 `uuid-utils` 패키지로 생성한다.

- Python에서는 `UserId = NewType("UserId", UUID)`처럼 엔티티별로 타입을 나눈다. `ProductId` 자리에 `OrderId`를 넘기면 타입 검사기가 잡는다. 지금 api에는 타입 검사기가 없다. 그래서 0단계에서 pyright를 추가하고 verify-shop에 단계로 넣는다. 검사기가 없으면 `NewType`은 아무것도 막지 못한다.
- TS에서는 생성 타입이 `string`이다. 프런트엔드에서 브랜드 타입은 쓰지 않는다. 생성된 타입 위에 수작업 브랜드를 얹으면 스키마와 따로 노는 두 번째 정의가 생기기 때문이다.

## 3. 엔티티와 테이블

| 엔티티 | 주요 컬럼 | 제약 |
| --- | --- | --- |
| `users` | `id`, `email CITEXT`, `password_hash`, `name`, `role`(`customer`, `admin`), `created_at` | `email` UNIQUE |
| `categories` | `id`, `parent_id NULL`, `slug`, `name`, `position` | `slug` UNIQUE, `parent_id` FK 자기 참조 |
| `products` | `id`, `category_id`, `slug`, `name`, `description`, `price Won`, `stock INT`, `status`(`DRAFT`, `ACTIVE`, `ARCHIVED`), `created_at`, `updated_at` | `slug` UNIQUE, `price >= 0`, `stock >= 0` |
| `product_images` | `id`, `product_id`, `object_key`, `position`, `width`, `height`, `content_type` | `object_key` UNIQUE, `(product_id, position)` UNIQUE |
| `carts` | `id`, `user_id`, `updated_at` | `user_id` UNIQUE. 사용자당 카트는 하나 |
| `cart_items` | `cart_id`, `product_id`, `quantity`, `added_at` | PK `(cart_id, product_id)`, `quantity BETWEEN 1 AND 99` |
| `orders` | `id`, `user_id`, `status`, `subtotal`, `shipping_fee`, `total`, 배송지 스냅샷 컬럼, `idempotency_key`, `payment_ref`, `tracking_no`, `cancel_reason`, `created_at`, `paid_at`, `shipped_at`, `cancelled_at` | 아래 상태 머신 절 참고 |
| `order_items` | `id`, `order_id`, `product_id`, `product_name`, `unit_price`, `quantity`, `line_total` | `line_total = unit_price * quantity`, `quantity >= 1` |

설계 결정은 다음과 같다.

- 상품은 삭제하지 않고 `ARCHIVED`로 바꾼다. `order_items.product_id`는 `ON DELETE RESTRICT`이다. 과거 주문이 가리키는 상품 행이 항상 남는다.
- `cart_items`에는 가격을 저장하지 않는다. 카트는 항상 현재 가격을 보여 준다. 가격은 주문 시점에 `order_items.unit_price`로 스냅샷된다.
- 카트 수량은 PK `(cart_id, product_id)` 덕분에 상품당 한 행이다. API는 `PUT /cart/items/{product_id}`에 `{ quantity }`를 보내 수량을 지정한다. 수량을 더하는 API는 두지 않는다. 저장은 `INSERT ... ON CONFLICT DO UPDATE SET quantity = excluded.quantity`이다. 재전송해도 수량이 두 배가 되지 않는다. "담기" 버튼은 클라이언트가 현재 수량에 1을 더한 값을 보낸다.
- 비로그인 카트는 이번 범위에 넣지 않는다. 카트 API는 로그인이 필요하다. 이 항목은 열린 결정에 적었다.
- 재고는 `products.stock` 한 컬럼이다. 별도 재고 테이블과 예약 테이블은 두지 않는다. 예약은 `PENDING` 주문이 대신한다(아래 참고).

## 4. 주문 상태 머신

### 전이표

상태 전이는 `orders/state.py`의 표 하나가 정한다. if/else 분기를 서비스 곳곳에 두지 않는다.

| 현재 상태 | 이벤트 | 다음 상태 | 부수 효과 |
| --- | --- | --- | --- |
| `PENDING` | `Pay(payment_ref)` | `PAID` | `paid_at` 기록 |
| `PENDING` | `Cancel(reason)` | `CANCELLED` | 재고 복원 |
| `PENDING` | `Expire` | `CANCELLED` | 재고 복원, `reason = EXPIRED` |
| `PAID` | `Ship(tracking_no)` | `SHIPPED` | `shipped_at` 기록 |
| `PAID` | `Cancel(reason)` | `CANCELLED` | 재고 복원, 환불은 열린 결정 |
| `SHIPPED`, `CANCELLED` | 모든 이벤트 | 없음 | `IllegalTransition` |

요청에 "PENDING → PAID → SHIPPED / CANCELLED"라고 되어 있어서 `PAID`에서 취소를 허용할지가 모호했다. `PAID` 취소를 허용하는 쪽으로 정했다. 실제 쇼핑몰은 배송 전 결제 취소를 받아야 하기 때문이다. 환불 연동은 결제사가 정해지면 붙인다.

### 표현 방식

두 형태를 비교했다.

| | A. 상태 컬럼 + 전이표 + DB CHECK | B. 이벤트 소싱 (`order_events` 누적) |
| --- | --- | --- |
| 현재 상태 조회 | 컬럼 하나 | 이벤트 재생 또는 별도 투영 |
| 불가능한 상태 차단 | DB CHECK와 타입 | 재생 코드에 의존 |
| 이력 | 상태별 타임스탬프 컬럼 | 전체 이력 |
| 구현 양 | 적음 | 많음 |

A를 고른다. 상태가 4개이고 이력 요구가 없다. B는 감사 로그가 요구사항이 되면 그때 `order_events`를 추가해도 A와 충돌하지 않는다.

### 불가능한 상태를 표현할 수 없게 하기

세 겹으로 막는다.

1. **DB.** 상태와 타임스탬프가 어긋난 행은 저장되지 않는다.
   - `CHECK ((status = 'PENDING') = (paid_at IS NULL AND cancelled_at IS NULL AND shipped_at IS NULL))`
   - `CHECK (status <> 'PAID' OR (paid_at IS NOT NULL AND payment_ref IS NOT NULL AND shipped_at IS NULL AND cancelled_at IS NULL))`
   - `CHECK (status <> 'SHIPPED' OR (paid_at IS NOT NULL AND shipped_at IS NOT NULL AND tracking_no IS NOT NULL))`
   - `CHECK (status <> 'CANCELLED' OR (cancelled_at IS NOT NULL AND cancel_reason IS NOT NULL AND shipped_at IS NULL))`
   - `CHECK (total = subtotal + shipping_fee)`
2. **도메인 타입.** `orders/state.py`에서 주문을 상태별 클래스의 합 타입으로 표현한다. 예를 들어 `PendingOrder`, `PaidOrder(paid_at, payment_ref)`, `ShippedOrder(..., tracking_no)`, `CancelledOrder(cancelled_at, reason)`이다. `ShippedOrder`에는 `tracking_no`가 필수이고 `PendingOrder`에는 그 필드가 없다. `transition(order, event) -> Order`는 순수 함수이고 표에 없는 조합이면 `IllegalTransition`을 던진다.
3. **API 경계.** 응답 스키마 `OrderOut`은 `status`를 판별자(discriminator)로 쓰는 Pydantic 합 타입이다. OpenAPI에는 `oneOf` + `discriminator`로 나간다. TS에서는 판별 유니온이 된다. 그래서 프런트엔드 코드가 `order.status === "SHIPPED"` 분기 안에서만 `order.tracking_no`에 접근할 수 있다.

### 동시성과 멱등성

- 전이는 조건부 UPDATE로 저장한다. `UPDATE orders SET status = :to, ... WHERE id = :id AND status = :from`. 영향받은 행이 0이면 다른 요청이 먼저 상태를 바꾼 것이다. 이때 409를 반환한다. 행 잠금(`SELECT ... FOR UPDATE`)은 쓰지 않는다.
- 같은 이벤트를 다시 보내면 결과가 같다. `PAID` 상태의 주문에 같은 `payment_ref`로 `Pay`가 다시 오면 성공으로 응답하고 아무것도 바꾸지 않는다. 결제사 웹훅이 재전송될 때 이 동작이 필요하다. `payment_ref`가 다르면 409이다.
- 취소의 재고 복원은 상태 UPDATE와 같은 트랜잭션에서 한다. 상태 UPDATE가 0행이면 재고도 바뀌지 않는다. 그래서 두 번 취소해도 재고가 두 번 늘지 않는다.

### 주문 생성 (체크아웃)

`POST /orders`는 `Idempotency-Key` 헤더가 필수다. 한 트랜잭션에서 다음을 순서대로 한다.

1. `(user_id, idempotency_key)`로 기존 주문을 찾는다. 있으면 그 주문을 그대로 반환한다. 이 쌍에는 UNIQUE 제약이 있다.
2. 카트 항목과 `ACTIVE` 상품을 읽는다. 카트가 비었거나 비활성 상품이 있으면 422를 반환한다.
3. 상품마다 `UPDATE products SET stock = stock - :q WHERE id = :id AND stock >= :q`를 실행한다. 0행이면 재고 부족이므로 롤백하고 409와 해당 상품 ID를 반환한다.
4. `cart/pricing.py`의 순수 함수로 `subtotal`, `shipping_fee`, `total`을 계산한다.
5. `orders`와 `order_items`를 삽입하고 카트를 비운다.

`PENDING` 주문은 재고를 잡고 있다. 결제되지 않은 주문이 재고를 계속 잡지 않도록 30분이 지난 `PENDING` 주문을 `Expire` 이벤트로 취소한다. 실행 주기는 1분이다. 이 작업은 위의 조건부 UPDATE를 그대로 쓴다. 그래서 두 인스턴스가 동시에 돌아도 같은 주문을 두 번 취소하지 않는다. 실행 위치(api 안의 주기 작업 또는 별도 worker 컨테이너)는 열린 결정이다.

## 5. 인증

### 비밀번호

- Argon2id를 쓴다. 라이브러리는 `argon2-cffi`의 `PasswordHasher`이다. 파라미터는 RFC 9106의 두 번째 권장값인 메모리 64 MiB, 반복 3, 병렬도 4로 시작한다.
- 로그인에 성공하면 `check_needs_rehash`를 호출한다. 파라미터가 바뀌었으면 그 자리에서 다시 해시해 저장한다. 별도 마이그레이션 작업이 필요 없다.
- 해싱은 CPU를 오래 쓴다. `asyncio.to_thread`로 이벤트 루프 밖에서 실행한다.
- 존재하지 않는 이메일로 로그인해도 더미 해시를 한 번 검증한다. 응답 시간으로 가입 여부를 알 수 없게 하기 위해서다.

### 토큰과 쿠키

| | access | refresh |
| --- | --- | --- |
| 형식 | JWT, HS256 | JWT, HS256, 서명 키는 access와 다름 |
| 수명 | 15분 | 14일 |
| 클레임 | `sub`, `role`, `exp`, `iat` | `sub`, `jti`, `fam`(토큰 계열 ID), `exp`, `iat` |
| 쿠키 이름 | `access_token` | `refresh_token` |
| 쿠키 속성 | `HttpOnly; Secure; SameSite=Lax; Path=/` | `HttpOnly; Secure; SameSite=Strict; Path=/api/auth` |
| 서버 검증 | 서명과 만료만 확인. Redis 조회 없음 | 서명, 만료, Redis 허용 목록 확인 |

- refresh 쿠키의 `Path=/api/auth` 덕분에 브라우저는 refresh 토큰을 인증 엔드포인트에만 보낸다. 일반 API 요청에는 실리지 않는다.
- access 토큰은 Redis를 확인하지 않는다. 그래서 로그아웃해도 이미 발급된 access 토큰은 최대 15분 동안 유효하다. 요청마다 Redis를 조회하지 않는 대신 받아들인 비용이다.
- 개발 환경의 compose는 HTTP라서 `Secure`를 끌 수 있어야 한다. `Settings.cookie_secure: bool` 하나로 제어한다.

### refresh 토큰 회전과 무효화 (Redis)

두 형태를 비교했다.

| | A. 허용 목록: 키가 있으면 유효 | B. 차단 목록: 키가 있으면 무효 |
| --- | --- | --- |
| Redis 데이터 유실 시 | 모두 로그아웃됨 (안전한 실패) | 폐기한 토큰이 다시 유효해짐 (위험한 실패) |
| 키 수 | 유효 세션 수 | 폐기 건수 |

A를 고른다. Redis에 영속화 설정이 없으면 재시작할 때마다 모든 사용자가 로그아웃된다. 그래서 compose의 redis에 `--appendonly yes`와 볼륨을 추가한다. 현재 `docker-compose.yml`에는 둘 다 없다.

동작은 다음과 같다.

- **로그인.** 새 `fam`과 `jti`를 만든다. `SET refresh:{jti} {user_id}:{fam} EX <남은 수명>`을 실행한다.
- **갱신 (`POST /auth/refresh`).** `GETDEL refresh:{jti}`를 실행한다. GETDEL은 원자적이라 같은 토큰으로 두 번 갱신할 수 없다.
  - 값이 있으면 같은 `fam`으로 새 `jti`를 발급한다. 이어서 `SET rotated:{old_jti} 1 EX 30`을 실행해 30초 유예 기록을 남긴다.
  - 값이 없고 `rotated:{jti}`가 있으면 동시 요청이 먼저 회전한 것이다. 204를 반환하고 쿠키를 새로 쓰지 않는다. 브라우저는 이미 앞선 응답에서 새 쿠키를 받았다. 클라이언트는 원래 요청을 다시 보낸다.
  - 둘 다 없으면 탈취된 토큰을 재사용한 것으로 본다. `SET revoked_fam:{fam} 1 EX 14d`를 실행해 그 계열 전체를 막고 401을 반환한다.
- **로그아웃.** `DEL refresh:{jti}`와 `SET revoked_fam:{fam}`을 실행하고 두 쿠키를 지운다.
- **전체 로그아웃.** `SET revoked_before:{user_id} <now> EX 14d`를 실행한다. 이 시각보다 `iat`가 이른 refresh 토큰은 거부된다.

유예 기록이 없으면 탭 두 개가 동시에 갱신할 때 두 번째 요청이 재사용으로 판정된다. 그러면 정상 사용자가 로그아웃된다. 클라이언트도 갱신 요청을 한 번에 하나만 보낸다. 하지만 탭 사이에는 이것을 보장할 수 없어서 서버의 유예 기록이 필요하다.

### CSRF

쿠키 인증이라 CSRF 방어가 필요하다. 미들웨어 하나에서 상태를 바꾸는 메서드(`POST`, `PUT`, `PATCH`, `DELETE`)에 두 검사를 한다.

1. **Origin 검사.** `Origin` 헤더가 허용 목록(`Settings.allowed_origins`)에 없으면 403을 반환한다. `Origin`이 없으면 `Sec-Fetch-Site`가 `same-origin`이어야 한다. 이 검사는 로그인 전 요청도 보호한다. 다른 사이트가 사용자를 공격자 계정으로 로그인시키는 login CSRF를 여기서 막는다.
2. **서명된 double-submit 토큰.** 로그인과 갱신 때 서버가 `csrf_token` 쿠키를 함께 설정한다. 이 쿠키는 HttpOnly가 아니다. 값은 `<random>.<HMAC(secret, fam + random)>`이다. 클라이언트는 이 값을 `X-CSRF-Token` 헤더로 보낸다. 서버는 헤더와 쿠키가 같은지, HMAC이 현재 refresh 계열(`fam`)과 맞는지 확인한다. 서명은 서브도메인에서 쿠키를 심는 공격(cookie tossing)을 막는다. 서명이 없으면 공격자가 같은 값을 쿠키와 헤더에 함께 넣을 수 있다.

`SameSite=Lax`는 세 번째 방어선이다. 하지만 같은 사이트의 서브도메인에는 효과가 없어서 이것만 믿지 않는다. `/auth/login`과 `/auth/register`는 세션 전이라 1번 검사만 적용한다.

## 6. 이미지 업로드 (S3 presigned)

### 흐름

1. 관리자가 `POST /admin/products/{id}/images/uploads`에 `content_type`과 `size`를 보낸다.
2. api가 `upload_id`를 만들고 `tmp/{upload_id}` 키로 **presigned POST**를 발급한다. 정책 조건은 `content-length-range 1..10MB`, 허용 `Content-Type`(`image/jpeg`, `image/png`, `image/webp`), 만료 5분이다.
3. 브라우저가 MinIO로 직접 업로드한다.
4. 관리자가 `POST /admin/products/{id}/images`에 `upload_id`를 보낸다. api가 `HEAD tmp/{upload_id}`로 크기와 타입을 확인한다. 이어서 `products/{product_id}/{upload_id}`로 서버 측 복사(CopyObject)를 하고 `product_images` 행을 삽입한다.
5. `tmp/` 접두사에는 버킷 수명 주기 규칙으로 1일 만료를 건다. 4단계까지 오지 않은 업로드는 자동으로 지워진다.

### 결정 이유

- **presigned PUT이 아니라 POST.** PUT 서명으로는 업로드 크기 상한을 강제할 수 없다. POST 정책의 `content-length-range`로는 강제할 수 있다.
- **DB에 `PENDING` 이미지 행을 두지 않는다.** 대안은 presign 시점에 `status = PENDING` 행을 만들고 확인 시 `READY`로 바꾸는 방식이다. 그러면 "행은 있는데 파일이 없는" 상태가 DB에 생긴다. 모든 조회가 `status = READY`를 걸어야 한다. 지금 방식에서는 `product_images` 행이 있으면 파일도 있다.
- **멱등성.** 4단계를 두 번 보내도 같은 결과가 나온다. `object_key`가 `products/{product_id}/{upload_id}`이고 UNIQUE이기 때문이다. 두 번째 요청은 기존 행을 반환한다. 복사 후 삽입 전에 실패하면 `tmp/` 원본이 남아 있으므로 다시 보내면 된다.
- **이미지 URL.** 공개 상품 이미지는 `products/` 접두사에 익명 읽기를 허용하고, 응답에는 `object_key`만 준다. 프런트엔드가 `Settings`의 공개 기본 URL과 합친다. 읽기용 presigned GET은 쓰지 않는다. 서명 URL은 매번 달라서 상품 목록 캐시와 브라우저 캐시가 모두 깨지기 때문이다.

## 7. Redis 상품 목록 캐시

### 키 설계

두 형태를 비교했다.

| | A. 세대 번호 | B. 패턴 삭제 |
| --- | --- | --- |
| 무효화 | `INCR products:gen` 한 번 | `SCAN` 후 `DEL`. 키 수에 비례 |
| 경쟁 조건 | 없음. 아래 참고 | 삭제와 재기록 사이에 오래된 값이 다시 들어갈 수 있음 |
| 남는 키 | TTL로 만료 | 없음 |

A를 고른다.

- 키 형식은 `products:list:{gen}:{sha1(정규화된 쿼리)}`이고 TTL은 300초이다.
- 쿼리는 Pydantic `ProductListQuery`로 파싱한다. 필드는 `category`, `sort`, `page`, `size`, `q`이다. 기본값을 채운 다음 키를 정렬한 JSON으로 직렬화한다. 그래서 `?page=1&size=20`과 `?size=20`이 같은 키가 된다.
- 읽기 순서는 `gen` 읽기, 캐시 조회, 없으면 DB 조회, 같은 `gen`으로 기록이다. 쓰기 쪽은 커밋한 다음에 `INCR products:gen`을 한다. 커밋 전에 DB를 읽은 요청은 이전 `gen` 키에 기록한다. 그 키는 이후 아무도 읽지 않는다. 그래서 오래된 값이 새 세대로 섞이지 않는다.
- `gen`을 올리는 작업은 상품, 카테고리, 상품 이미지의 생성, 수정, 보관이다. 이 호출은 `catalog/cache.py`의 `invalidate()` 한 곳에만 있다.
- 목록 응답의 재고는 숫자가 아니라 `in_stock: bool`이다. 캐시가 최대 5분 늦을 수 있어서다. 정확한 재고는 상품 상세와 체크아웃이 DB에서 확인한다.
- Redis 장애는 캐시 미스로 처리하고 DB로 바로 간다. 캐시가 없어도 결과는 같다. refresh 토큰 검증은 그렇지 않다. Redis가 없으면 갱신은 503을 반환한다.

### Redis 키 전체 목록

| 키 | 값 | TTL | 소유 모듈 |
| --- | --- | --- | --- |
| `products:gen` | 정수 | 없음 | `catalog/cache.py` |
| `products:list:{gen}:{hash}` | 목록 응답 JSON | 300초 | `catalog/cache.py` |
| `refresh:{jti}` | `{user_id}:{fam}` | refresh 남은 수명 | `auth/tokens.py` |
| `rotated:{jti}` | `1` | 30초 | `auth/tokens.py` |
| `revoked_fam:{fam}` | `1` | 14일 | `auth/tokens.py` |
| `revoked_before:{user_id}` | 유닉스 시각 | 14일 | `auth/tokens.py` |

## 8. API 경계와 TS 타입 생성

### 도구 선택

| | A. `openapi-typescript` + `openapi-fetch` | B. orval 또는 hey-api로 클라이언트 전체 생성 |
| --- | --- | --- |
| 생성물 | 타입 파일 하나 | 타입, fetch 함수, react-query 훅 |
| 런타임 코드 | `openapi-fetch` 약 6KB | 생성 코드 전체 |
| 판별 유니온 | `oneOf` + `discriminator`를 지원 | 도구 설정에 따라 다름 |

A를 고른다. 생성된 런타임 코드를 리뷰할 필요가 없다. 타입은 스키마에서만 나온다. 데이터 패칭 방식(서버 컴포넌트 우선)은 생성기가 아니라 앱이 정한다.

### 파이프라인

1. `apps/api/scripts/export_openapi.py`가 서버를 띄우지 않고 `app.openapi()`를 import해 JSON으로 쓴다.
2. 결과는 `apps/web/src/lib/api/openapi.json`에 저장한다.
3. `openapi-typescript`가 이 JSON에서 `apps/web/src/lib/api/schema.d.ts`를 만든다.
4. 두 파일 모두 커밋한다. web의 Docker 빌드 컨텍스트가 `apps/web`이라서 파일이 그 안에 있어야 한다.
5. verify-shop에 계약 검사 단계를 추가한다. 1~3을 다시 실행하고 `git diff --exit-code`로 차이를 확인한다. 생성 파일을 손으로 고치거나 api만 바꾸고 재생성을 잊으면 이 단계가 실패한다.

### 스키마 규칙 (api 쪽)

- 입력 모델은 `model_config = ConfigDict(extra="forbid")`이다. 모르는 필드가 오면 422를 반환한다.
- `operationId`는 `generate_unique_id_function`으로 `{tag}_{route_name}` 형식에 고정한다. 기본값은 경로가 바뀌면 이름도 바뀌기 때문이다.
- 오류 응답은 하나의 `ErrorOut { code: ErrorCode, message: str, details: dict | None }`이다. `ErrorCode`는 `StrEnum`이라 TS에서 문자열 리터럴 유니온이 된다. 예를 들어 `OUT_OF_STOCK`, `ILLEGAL_TRANSITION`, `IDEMPOTENCY_CONFLICT`가 있다.
- 각 라우트에 `responses={409: {"model": ErrorOut}}`처럼 가능한 오류 응답을 선언한다. 그래야 생성된 타입이 오류 응답의 형태도 안다.

### 클라이언트 (web 쪽)

- `src/lib/api/client.ts`는 브라우저용이다. `openapi-fetch`의 `createClient({ baseUrl: "/api" })`를 쓰고 미들웨어 두 개를 붙인다.
  - CSRF 미들웨어는 `csrf_token` 쿠키를 읽어 `X-CSRF-Token` 헤더에 넣는다.
  - 401 미들웨어는 `/api/auth/refresh`를 한 번 호출한다. 동시에 들어온 401은 같은 Promise를 기다린다. 그다음 원래 요청을 한 번 다시 보낸다.
- `src/lib/api/server.ts`는 서버 컴포넌트용이다. `baseUrl`은 `http://api:8000`이고 `cookies()`의 값을 그대로 전달한다.
- `src/proxy.ts`(Next 16에서 `middleware.ts`의 새 이름)는 보호 경로에서 access 쿠키의 `exp`를 서명 검증 없이 읽는다. 만료됐고 refresh 쿠키가 있으면 api의 refresh를 호출하고 응답의 `Set-Cookie`를 그대로 넘긴다. 서명 검증은 api가 한다. web은 JWT 비밀키를 갖지 않는다.

## 9. 실행 순서와 throughput checkpoint

### 단계와 각 단계의 확인 방법

각 단계는 verify-shop이 통과한 상태에서 끝난다. 다음 단계는 그 뒤에 시작한다.

| 단계 | 내용 | 단계 끝의 확인 |
| --- | --- | --- |
| 0 | `core/`(Won, ID, ErrorOut), `infra/`, pyright, OpenAPI 내보내기와 생성 파이프라인, verify-shop의 계약 검사와 pyright 단계, redis AOF | `/health`의 생성 타입이 커밋되고 계약 검사와 pyright가 통과 |
| 1 | 8개 테이블과 모든 CHECK 제약을 담은 첫 마이그레이션 | `alembic upgrade head` 후 `psql \d+ orders`에 CHECK가 보임. 잘못된 상태 행 INSERT가 거부됨 |
| 2a | 인증: 가입, 로그인, 갱신, 로그아웃, CSRF 미들웨어 | pytest로 회전, 재사용 탐지, 30초 유예 확인. E2E로 로그인 후 쿠키 속성 확인 |
| 2b | 카탈로그: 카테고리, 상품 CRUD, 목록 캐시, 이미지 업로드 | pytest로 캐시 세대 확인. MinIO에 실제 업로드 후 `product_images` 행 확인 |
| 3 | 카트 | 같은 상품을 두 번 담아도 한 행 |
| 4 | 주문: `state.py` 전이표, 체크아웃, 만료 작업 | 전이표의 모든 칸을 pytest로 확인. 같은 `Idempotency-Key` 두 번에 주문 하나. 재고 부족 시 409 |
| 5 | web 화면: 목록, 상세, 카트, 체크아웃, 주문 내역, 관리자 상품 | 기능별 E2E와 verify-shop 기능 지도 갱신 |

### Throughput checkpoint

- **먼저 끝나야 하는 단계.** 0단계와 1단계이다. 이후 모든 작업이 `core/` 타입, 테이블, 생성 타입 파이프라인을 쓴다.
- **독립 작업 흐름.** 2a(인증)와 2b(카탈로그)는 파일이 겹치지 않아 병렬로 할 수 있다. 3은 2b의 `products`가 필요하다. 4는 3이 필요하다. 5는 API별로 해당 백엔드 단계가 끝난 뒤 병렬로 할 수 있다.
- **공유되는 상태.**
  - Alembic 리비전 체인이 공유된다. 두 작업이 동시에 리비전을 만들면 head가 둘로 갈라진다. 그래서 1단계에서 8개 테이블을 한 리비전으로 만든다. 그 뒤 스키마 변경은 한 번에 한 작업만 한다.
  - `openapi.json`과 `schema.d.ts`도 공유된다. 손으로 병합하지 않는다. 충돌이 나면 재생성한다.
  - `main.py`의 라우터 등록도 공유된다. 한 줄씩이라 충돌이 나도 해결하기 쉽다. 그래서 따로 분리하지 않는다.
- **가장 작은 안전한 분할.** 0, 1단계는 작업자 하나가 맡는다. 2단계에서만 두 작업자로 나눈다. 3, 4단계는 데이터가 이어지므로 한 작업자가 순서대로 한다.

## 10. 열린 결정

| 항목 | 현재 안 | 결정이 필요한 이유 |
| --- | --- | --- |
| `PAID` 취소 시 환불 | 상태만 `CANCELLED`, 환불은 수동 | 결제사가 정해져야 함 |
| 결제 연동 | `Pay` 이벤트를 관리자 엔드포인트로만 발생 | 결제사 웹훅 형식이 정해져야 함 |
| 비로그인 카트 | 범위 밖 | 로그인 시 병합 규칙이 필요해짐 |
| 만료 작업 실행 위치 | api 안의 주기 작업 | api를 여러 개 띄우면 worker 분리가 나음. 조건부 UPDATE 덕분에 중복 실행은 안전 |
| 배송비 규칙 | `pricing.py`의 상수(예: 5만 원 이상 무료) | 사업 규칙 |
| 카테고리 깊이 | 자기 참조, 깊이 제한 없음 | 2단 고정이면 쿼리가 단순해짐 |
