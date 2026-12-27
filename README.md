# kittyson

kitty + JSON. 매일 바뀌는 고양이 배경 위에 위젯 JSON을 생긴 그대로 띄우는 화면.

```json
{
  "time": "14:01:53",
  "date": "2026-11-10",
  "weekday": "화요일",
  "weather": "☁️ 11° ↑14 ↓6",
  "quote": "천 리 길도 한 걸음부터 시작된다",
  "by": "노자"
}
```

## 실행

```sh
uv sync
docker compose -f docker-compose.dev.yml up -d --wait   # PostgreSQL (localhost:5433)
uv run uvicorn kittyson.main:app --reload   # http://localhost:8000
uv run pytest
```

| 경로 | 설명 |
|---|---|
| `/` | 화면 (정사각형 카드) |
| `/api/today` | 사진을 뺀 오늘 전부. `widget` 은 위 JSON이고(`time`, `date` 는 요청 순간의 서버 시각, 24시간제), `cat` 은 사진의 날짜와 출처, 그 사진 위에서 잘 읽히는 글자색(`theme`)이다. `quote` 는 명언의 날짜와 출처다. 오늘 고양이나 명언이 없으면 503 |
| `POST /api/rating` | 오늘의 고양이나 명언에 대한 평가 하나 (아래 "평가") |
| `POST /api/make` | 오늘이나 내일 것을 직접 만들기. 토큰이 있어야 한다 (아래 "직접 만들기") |
| `/cat/today.jpg` | 오늘의 고양이, 1024×1024 |
| `/healthz` | 상태 |

## 하루치 미리 만들기

고양이와 명언은 화면을 요청할 때 만들지 않는다. [scheduler.py](src/kittyson/scheduler.py)가 전날 23:00에 다음 날 것을 만들어 두고, 요청은 저장된 것을 읽기만 한다.

- 스케줄러는 하루에 한 번, 23:00 정각에 돈다. 그때까지는 자고 있고, 중간에 확인하지 않는다.
- 서버가 켜질 때 한 번 더 돈다. 오늘 것이 없으면(처음 켰을 때, 밤새 꺼져 있었을 때) 그때 만든다.
- 실패하면 10분마다 다시 해서 모두 6번 시도한다(23:00, 23:10, 23:20, 23:30, 23:40, 23:50). 날이 바뀌기 전에 끝난다.
- 처음 실패했을 때와 6번 모두 실패했을 때 텔레그램으로 알린다([notify.py](src/kittyson/notify.py)). `.env` 에 `KITTYSON_TELEGRAM_TOKEN`(텔레그램의 @BotFather 에서 만든 봇의 토큰)과 `KITTYSON_TELEGRAM_CHAT`(알림을 받을 채팅의 id)이 있어야 하고, 없으면 로그에만 남는다.
- 끝내 못 만든 날에는: 대신 나오는 것이 없다. 고양이나 명언 중 하나라도 없으면 `/api/today` 가 503을 준다(앱은 마지막으로 받은 화면을 그대로 보여 준다). 아래처럼 직접 만들 수 있다.

### 직접 만들기

```sh
curl -X POST https://kit-son.site/api/make -H "Authorization: Bearer $KITTYSON_ADMIN_TOKEN"
```

- 오늘 것 중 없는 것만 만든다. 이미 있는 고양이나 명언은 그대로 둔다. 내일 것은 주소 뒤에 `?day=2026-12-28` 처럼 날짜를 붙인다. 다른 날은 400.
- 끝날 때까지 기다렸다가 답한다. 다 되면 200과 `{"day": "2026-12-27", "failed": {}}`, 안 된 것이 있으면 502와 함께 `failed` 에 이유가 나온다. 스케줄러가 만드는 중이면 그것이 끝난 다음에 한다.
- 100초를 넘기면 Cloudflare가 먼저 524로 끊는다. 서버는 계속 만들고 있으니 `/api/today` 로 확인하거나, 집 안에서 `http://<홈서버>:8787/api/make` 를 쓴다.
- 토큰은 `KITTYSON_ADMIN_TOKEN` 이다. 틀리면 401이고, 정해 두지 않으면 아무도 쓰지 못한다.

## 고양이 사진

- 하루에 한 장을 두 곳에서 하루씩 번갈아 받아 온다. 그날 차례인 곳이 안 되면 다른 곳에서 받는다([pick.py](src/kittyson/cats/pick.py)).
  - [Pixabay](https://pixabay.com)([pixabay.py](src/kittyson/cats/pixabay.py)): 고양이 사진 검색 결과를 인기순으로, 500장을 다 쓰면 최신순으로. `.env` 에 `KITTYSON_PIXABAY_KEY` 가 있어야 한다(무료, 로그인하면 [API 문서](https://pixabay.com/api/docs/)에 나온다). 없으면 Commons만 쓴다.
  - [Wikimedia Commons](https://commons.wikimedia.org)([wikimedia.py](src/kittyson/cats/wikimedia.py)): 심사를 거친 "고양이 우수 사진" 300장쯤을 최신순으로. 키가 필요 없다. 작가와 라이선스를 밝혀야 하는 사진이라 웹은 슬라이더 옆의 ⓘ 버튼, 앱은 평가 화면에서 보여 준다(`credit`).
- 아직 쓰지 않은 다음 사진 다섯 장을 내려받고, 그중 하나를 Claude가 고른다. 평가가 없으면 그중 첫 고양이 사진이고, 평가가 쌓이면 취향에 가장 맞는 사진이다(아래 "평가"). 고르지 않은 사진은 다음 날 다시 후보가 된다.
- 같은 사진은 두 번 나오지 않는다. 쓴 사진의 id는 `cats` 표에(`photo_id`), 고르는 길에 고양이가 아니거나 취향에 맞지 않아서 넘긴 사진의 id는 `skipped_photos` 표에 적어 두고, 새로 고를 때 이 id들을 건너뛴다([daily.py](src/kittyson/cats/daily.py)).
- 검색 결과에는 고양이가 아닌 사진도 섞여 있고, 정사각형이 아닌 사진은 양옆이 잘린다. 그래서 두 번 확인한다([words.py](src/kittyson/cats/words.py), [check.py](src/kittyson/cats/check.py)). 사진 설명에 lion, tiger 같은 단어가 없어야 하고(Pixabay는 태그에 cat, kitten 같은 단어도 있어야 한다), 그다음 Claude가 화면에 나갈 정사각형을 보고 고를 때 고양이가 아닌 것을 가려낸다(기본 `claude-opus-5-5`, `KITTYSON_CAT_MODEL`). 다섯 장에 고양이가 하나도 없으면 실패로 치고, 다시 할 때 다음 다섯 장을 본다.
- Claude를 못 부르면(토큰 없음 등) 고양이를 만들지 못한 것으로 친다. 다시 할 때는 같은 다섯 장을 본다. 인증은 아래 명언과 같다.
- 한 번 만든 날의 고양이는 바뀌지 않는다. 사진은 `data/cats/daily/YYYY-MM-DD.jpg` 에, 출처와 id, 글자색은 `cats` 표에 있다.
- 그날 고양이를 바꾸고 싶으면 그 사진의 id를 `skipped_photos` 에 적고, 그날의 행과 투표를 지운 뒤 서버를 다시 시작한다. id를 적지 않으면 같은 사진이 다시 뽑힌다.
  ```sql
  INSERT INTO skipped_photos SELECT photo_id FROM cats WHERE day = '2026-12-26' ON CONFLICT DO NOTHING;
  DELETE FROM cats WHERE day = '2026-12-26';
  DELETE FROM votes WHERE day = '2026-12-26' AND kind = 'cat';
  ```

## 오늘의 명언

`quote` 는 실제 인물이 남긴 동기부여 명언이고, `by` 는 그 말을 한 사람이다. 두 가지 방법을 하루씩 번갈아 쓰고, 그날 방법이 안 되면 다른 방법을 쓴다([write.py](src/kittyson/quotes/write.py)의 `Turns`).

- **Claude가 떠올리기**(`ClaudeQuoteWriter`): 날짜·요일을 넘겨서 받는다.
- **가져온 말에서 고르기**(`FoundQuoteWriter`): [위키인용집](https://ko.wikiquote.org)에서 용기, 도전, 노력 같은 말이 나오는 문서 50개를 읽어 온다([wikiquote.py](src/kittyson/quotes/wikiquote.py)). 가사, 영화 대사, 잘못 알려진 말도 섞여 있어서 Claude가 그중 하나를 번호로 고른다. 문장은 실린 그대로 쓰인다.

한번 나온 명언은 다시 나오지 않는다. Claude에게는 최근 60개와 평가를 넘기고, 고른 명언은 지금까지의 명언 전부와 비교한다(띄어쓰기와 문장부호는 무시하고, 한쪽이 다른 쪽에 들어 있어도 같은 것으로 본다). 겹치면 실패로 치고 다른 방법을 쓴다.

- 명언은 일부를 떼어 내지 않고 전체를 싣는다. 그래서 처음부터 짧은 명언을 고르게 한다. 32자 이내를 부탁하고, 36자를 넘는 명언과 9자를 넘는 이름은 저장하지 않고 실패로 친다(`Quote.LIMITS`). 46mm 워치에서 명언이 세 줄, 이름이 한 줄에 들어오는 길이다.
- Claude가 떠올린 명언은 따로 검증하지 않는다. 출처가 분명한 말만 고르라고 시키지만, 틀릴 수 있다. 의심스러우면 `by` 를 보고 확인한다.
- 전날 23:00에 골라 `quotes` 표에 확정한다(위의 "하루치 미리 만들기"). 끝내 못 고른 날에는 고양이처럼 오류(`NoQuote`)를 낸다.
- 인증은 `claude` CLI와 같다. 서버는 `.env` 의 `CLAUDE_CODE_OAUTH_TOKEN`(`claude setup-token` 으로 발급) 또는 `ANTHROPIC_API_KEY`, 로컬은 `claude` 로그인 상태면 된다. 없으면 명언을 만들지 못한다.
- 그날 명언을 바꾸고 싶으면 `quotes` 와 `votes`(`kind = 'quote'`)에서 그날의 행을 지우고 서버를 다시 시작한다. 모델은 `KITTYSON_QUOTE_MODEL`(기본 `claude-opus-5-5`. 실제로 한 말인지 가려내는 일이라 작은 모델보다 낫다).

## 평가

그날의 고양이와 명언에 👍 나 👎 를 누를 수 있다. 아이폰 앱은 카드 아래, 워치 앱은 json이나 photo 모드에서 길게 누르기다. 웹 화면에는 없다. 같은 버튼을 다시 누르면 취소된다.

- 모두가 같은 고양이와 명언을 보므로 표를 합산한다. 표는 `votes` 표에 하나씩 남는다([ratings.py](src/kittyson/ratings.py)).
- 앱은 고양이와 명언마다 날마다 새 임의의 id(`voter`)를 만들어 표와 함께 보낸다. 같은 id가 다시 오면 표를 더하지 않고 바꾼다.
- id는 보내는 쪽이 만드는 값이라, API를 직접 부르면서 id를 바꾸면 여러 번 낼 수 있다. 이상하면 `votes` 에서 지운다. 셈은 만들 때마다 새로 하므로 다른 것은 고치지 않아도 된다.
- 👍 가 더 많은 날은 좋아한 날, 👎 가 더 많은 날은 별로인 날이고, 같으면 아무것도 아니다. 다음 날 것을 만드는 23:00에 이렇게 쓰인다. 그때 오늘 것은 아직 투표 중이라 어제 것까지만 본다.
  - **고양이**: 지금까지의 좋아한 사진과 별로였던 사진에서 무작위로 다섯 장씩 골라 후보 다섯 장과 함께 Claude에게 보여 주고, 취향에 가장 맞는 것을 고르게 한다. 별로였던 사진과 같은 이유로 별로일 것이 분명한 후보는 다시 보지 않는다.
  - **명언**: 좋아한 명언과 별로였던 명언을 무작위로 20개씩 Claude에게 넘긴다. 매번 다르게 뽑아서 오래된 평가도 반영된다.
- 오늘 것만 평가를 받는다.

## 날씨

`weather` 는 `아이콘 현재기온 ↑최고 ↓최저` 다. 위젯에서 항상 한 줄에 들어오도록 짧게 유지한다. 화면과 위젯은 이 줄을 다음 줄로 넘기지 않고, 폭이 모자라면 글자를 줄인다.

## 모드

웹 화면 오른쪽 아래의 슬라이더로 세 가지 모드를 바꾼다([app.js](src/kittyson/static/app.js)). 글자색과는 별개이고, 모드와 숫자는 그 기기의 브라우저에 저장된다.

| 슬라이더 | 모드 | 모양 |
|---|---|---|
| 왼쪽 | 고양이 + JSON | 기본 |
| 가운데 | 사진 강조 | JSON 글자를 흐리게 |
| 오른쪽 | 숫자 세기 | `"count"` 줄이 붙는다. 한 번 터치 +1, 두 번 터치 −1, 세 번 터치 0으로 |

애플워치 앱은 여기에 타이머를 더한 네 모드를 가진다(아래). 아이폰 위젯에는 모드가 없고 고양이와 JSON만 보여 준다.

## 글자색

글자색은 고정이 아니라 그날 사진을 보고 정한다. 서버가 그날의 고양이를 만들 때 [theme.py](src/kittyson/theme.py) 가 사진 전체의 밝기와 색을 재서(JSON이 사진 전체를 덮기 때문이다) `cats` 표에 `theme` 으로 저장한다.

- 밝은 글자와 어두운 글자 중 사진의 더 넓은 부분에서 읽히는 쪽을 고른다.
- 키와 문자열 색의 밝기는 사진의 중간 밝기에 맞추고, 색상은 사진의 주된 색과 겹치지 않게 고른다.
- 글자 뒤 후광은 글자와 부딪히는 부분이 많을수록 진해진다.
- 사진 위에 어두운 막은 깔지 않는다. 고양이는 그대로 두고 글자만 바뀐다.

화면과 위젯은 `/api/today` 의 `cat.theme` 을 받아 그대로 칠한다.

## 아이폰·애플워치

네이티브 앱과 위젯이 `clients/apple/` 에 있다(SwiftUI, WidgetKit). 워치 앱은 워치페이스처럼 켜 두고 쓰는 화면이다. 디지털 크라운으로 모드를 바꾸고 터치로 타이머를 돌리거나 숫자를 센다. 아이폰 홈 화면 위젯은 같은 화면을 보여 주기만 한다. 설치 방법과 워치페이스처럼 쓰는 설정은 [clients/apple/README.md](clients/apple/README.md).

## 배포

다른 프로젝트와 공유하는 게 없는 독립 스택이다([docker-compose.yml](docker-compose.yml)). 컨테이너는 앱과 PostgreSQL 둘이고, 앱을 홈서버의 `8787` 포트로 연다. 집 와이파이나 Tailscale 안에서 `http://<홈서버>:8787` 로 접속한다.

`main`에 push하면 다음 순서로 진행된다([.github/workflows/main.yml](.github/workflows/main.yml)).

1. 테스트
2. Docker Hub `:latest` 빌드·푸시
3. Tailscale + SSH로 홈랩 `~/kittyson`에 compose 파일과 `.env`를 쓰고 `docker compose up -d` 실행

배포 시크릿이 하나라도 없거나 `ENV_FILE_CONTENT` 에 꼭 있어야 할 줄이 빠지면 2, 3번은 실패하지 않고 건너뛴다. 무엇이 없는지는 실행 기록의 경고에 나온다.

### 처음 한 번만

**GitHub Secrets**. do-your-english-homework 저장소와 같은 값이다.

- `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`
- `TS_OAUTH_CLIENT_ID`, `TS_OAUTH_SECRET`: Tailscale OAuth 클라이언트. `tag:ci` 태그가 필요하다.
- `SERVER_TS_IP`, `SSH_PRIVATE_KEY`: 홈랩의 `deploy` 유저
- `ENV_FILE_CONTENT`: 서버의 `.env` 가 될 내용 전부. 배포할 때마다 통째로 바뀐다. GitHub에 넣은 값은 다시 볼 수 없으니 따로 적어 둔다(서버의 `~/kittyson/.env` 에도 있다). 나머지 설정은 [.env.example](.env.example) 참고.
  - `POSTGRES_PASSWORD`: 서버 PostgreSQL의 비밀번호. 영문자와 숫자로만 짓는다(`openssl rand -hex 24`). DB가 처음 뜰 때 정해지므로, 나중에 바꾸려면 DB에서도 `ALTER USER kittyson PASSWORD '...'` 를 해야 한다.
  - `CLAUDE_CODE_OAUTH_TOKEN`: 없으면 고양이와 명언을 만들지 못해서 화면이 나오지 않는다.
  - `COMPOSE_PROFILES=tunnel`, `TUNNEL_TOKEN`: 공개 주소(아래).
  - 선택: `KITTYSON_ADMIN_TOKEN`(`POST /api/make`), `KITTYSON_PIXABAY_KEY`, `KITTYSON_TELEGRAM_TOKEN` 과 `KITTYSON_TELEGRAM_CHAT`.

**공개 HTTPS 주소**는 Cloudflare Tunnel로 연다.

1. Zero Trust → Networks → Tunnels 에서 터널을 만들고 토큰을 복사한다.
2. 터널의 Route를 추가한다: `<도메인>` → `http://app:8000`
3. `ENV_FILE_CONTENT`에 두 줄을 넣는다.
   ```
   COMPOSE_PROFILES=tunnel
   TUNNEL_TOKEN=...
   ```

### 운영

- 서버에서 직접 다루기: `cd ~/kittyson && docker compose logs -f app` (`restart`, `down`도 같은 폴더에서).
- 로그는 두 곳에 남는다. `docker compose logs`(컨테이너를 다시 만들면 사라짐, 10MB × 3개 상한)와 `~/kittyson/data/logs/app.log`(계속 남음, 5MB × 4개 = 최대 20MB에서 오래된 것부터 지워짐).
- 데이터는 두 곳에 있다. 고양이 사진(`cats/daily`)과 로그(`logs`)는 `~/kittyson/data`에, 고양이와 명언과 투표의 기록은 PostgreSQL(도커 볼륨 `kittyson_db`)에 있다. 표는 넷이다: `cats`, `skipped_photos`, `quotes`, `votes`([schema.sql](src/kittyson/schema.sql)). `docker compose down -v` 는 이 볼륨까지 지우니 쓰지 않는다.
- DB 들여다보기: 서버에서 `docker compose exec db psql -U kittyson`. DBeaver 같은 도구로는 `ssh -L 5434:localhost:5433 <홈서버>` 를 켜 두고 `localhost:5434` 로 접속한다(사용자와 DB 이름 `kittyson`).
- 백업: `docker compose exec -T db pg_dump -U kittyson kittyson > kittyson.sql`. 자동으로 돌지는 않는다.
- 표의 모양은 앱이 켜질 때 [schema.sql](src/kittyson/schema.sql)로 만든다. 이미 있는 표는 그대로 두므로, 열을 더하거나 바꿀 때는 `ALTER TABLE` 문을 그 파일에 더한다.

설정은 `.env.example` 참고. 계획은 `PLAN.md`. 요청마다 바뀐 것은 [CHANGES.md](CHANGES.md).
