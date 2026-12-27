# App Store에 올릴 글

App Store Connect의 칸에 그대로 옮겨 적는 초안이다. 스크린샷은 [screenshots/](screenshots/)에 있다.

## 앱 정보

| 칸 | 값 |
|---|---|
| 이름 | kittyson |
| 부제 | 고양이 사진 위의 JSON 시계 |
| 기본 언어 | 한국어 |
| 번들 ID | com.ghkdgus29.kittyson |
| 카테고리 | 유틸리티 (보조: 라이프스타일) |
| 연령 등급 | 4+ |
| 가격 | 무료 |
| 개인정보 처리방침 URL | https://github.com/ghkdgus29/kittyson/blob/main/PRIVACY.md |
| 지원 URL | https://github.com/ghkdgus29/kittyson |

## 프로모션 텍스트

매일 새 고양이, 그리고 그 위에 JSON으로 적힌 오늘의 시간과 날씨와 명언.

## 설명

kittyson은 매일 바뀌는 고양이 사진 위에 시간, 날짜, 요일, 날씨, 오늘의 명언을 JSON으로 보여 주는 앱입니다.

JSON은 개발자가 데이터를 적을 때 쓰는 형식입니다. "weekday": "토요일"처럼 이름과 값을 짝지어 적습니다. kittyson은 오늘 하루를 그 모양 그대로 보여 줍니다.

{
  "time": "09:41:00",
  "date": "2026-11-21",
  "weekday": "토요일",
  "weather": "맑음 12° ↑15 ↓7",
  "quote": "시련은 있어도 실패는 없다",
  "by": "정주영"
}

Apple Watch 앱
• 화면 전체가 고양이와 JSON입니다.
• 디지털 크라운을 돌리면 모드가 바뀝니다. JSON, 타이머, 숫자 세기, 사진 보기가 있습니다.
• 타이머: 숫자를 터치하면 시작하고, 끝나면 진동으로 알려 줍니다. 손목을 세게 흔들면 진동이 멈춥니다. 자주 쓰는 시간 네 개는 1분부터 60분까지 바꿀 수 있습니다.
• 숫자 세기: 한 번 터치하면 +1, 두 번 터치하면 −1, 세 번 터치하면 0이 됩니다.
• 컴플리케이션에서 날씨와 명언을 볼 수 있습니다.

평가하기
• 오늘의 고양이와 명언에 좋아요나 별로예요를 누를 수 있습니다. 모인 평가는 다음 고양이와 명언을 고르는 데 쓰입니다.
• 아이폰은 카드 아래에서, 워치는 화면을 길게 눌러 평가합니다.

iPhone 위젯
• 홈 화면에 오늘의 고양이와 JSON을 올려 둡니다.

알아 두실 것
• 고양이 사진과 명언은 하루에 한 번 바뀝니다.
• 날씨는 서울 기준입니다.
• 계정이 없습니다. 평가는 누가 보냈는지 알 수 없게 임의의 번호와 함께 보냅니다.

설명 칸은 이모지를 받지 않는다("invalid characters"). 그래서 날씨 줄의 ☀️ 를 "맑음"으로 적었다.

## 이 버전의 새로운 기능 (1.1)

• 오늘의 고양이와 명언에 좋아요와 별로예요를 누를 수 있습니다. 모인 평가는 다음 고양이와 명언을 고르는 데 쓰입니다.
• 사진 작가와 명언의 출처를 볼 수 있습니다.
• Apple Watch에서 타이머가 울릴 때 손목을 세게 흔들면 진동이 멈춥니다.

## 키워드

고양이,JSON,개발자,시계,위젯,타이머,카운터,명언,날씨,워치,코딩,귀여운

## 앱이 수집하는 개인정보 (개인정보 라벨)

1.1부터 "데이터를 수집함"이다. 앱이 좋아요·별로예요를 서버로 보내고, 서버가 그 표를 계속 저장한다.

| 물음 | 답 |
|---|---|
| 데이터 종류 | 사용 데이터 → 제품 상호 작용(Product Interaction) |
| 쓰는 곳 | 앱 기능(App Functionality) |
| 사용자와 연결되는가 | 아니요. 표와 함께 가는 id는 고양이와 명언마다 날마다 새로 만드는 임의의 값이다 |
| 추적에 쓰는가 | 아니요 |

계정, 위치, 광고, 분석 도구는 없다. 서버의 접속 기록에 IP 주소가 남지만 요청에 답하는 데만 쓰고 사용자와 연결하지 않는다. 1.0은 "데이터를 수집하지 않음"이었다.

## 심사 메모 (App Review Information, Notes)

1.0 때 App Review가 물었던 여섯 가지(Guideline 2.1)의 답에 1.1에서 바뀐 것을 더한 글이다.

```
kittyson has no account, no sign-in, no user-generated content and no paid content.

1. New in 1.1
- Thumbs up or down for the cat and the quote of the day. A rating is anonymous: it is sent with a random id that is new for each day's cat and quote. Ratings are not shown to anyone; the server uses the totals when it picks later photos and quotes.
- The author, source and license of the photo and the quote are shown.
- On Apple Watch, shaking the wrist stops the timer's vibration (if the system's alarm alert is showing, it is closed with its Stop button). The motion sensor is on only while the timer rings, and its data stays on the watch.

2. Purpose and audience
kittyson is a small clock app for people who like cats, and for developers who enjoy seeing their day written as JSON. Over a cat photo that changes once a day it shows the time, date, weekday, the weather in Seoul and a quote of the day, as JSON text. It gives a watch screen and a Home Screen widget that are readable at a glance and pleasant to look at. On Apple Watch it also has a timer and a tap counter.

3. How to reach the main features
No setup, login or sample files are needed. The app only needs an internet connection.
- iPhone app: open it. It shows today's card, the ratings with the sources under it, and a short guide.
- iPhone widget: touch and hold the Home Screen > Edit > Add Widget > kittyson.
- Apple Watch app: open kittyson on the watch. Turn the Digital Crown to switch between four modes: JSON, timer, counter, photo.
- Rating on the watch: touch and hold the screen in the JSON or photo mode.
- Timer: tap one of the four lengths to start it. Double-tap to cancel. When it ends the watch taps the wrist; one tap, or shaking the wrist hard two or three times, stops it. Touch and hold a length to change it with the Digital Crown (1 to 60 minutes).
- Counter: one tap adds 1, a double tap takes 1 off, a triple tap resets to 0.
- Watch complications: touch and hold the watch face > Edit > Complications > kittyson (weather and quote).

4. External services
The app talks to one server only, our own, at https://kit-son.site. It is public and needs no login. It gives the app the day's photo and the JSON.
Behind the app, our server uses:
- Pixabay (pixabay.com) and Wikimedia Commons (commons.wikimedia.org) for the cat photos
- Korean Wikiquote (ko.wikiquote.org) for some of the quotes
- Open-Meteo (open-meteo.com) for the weather
- Anthropic's Claude API to pick each day's quote from quotations of real people, and to pick a photo that shows a cat
There is no authentication service, payment processor, advertising or analytics.

5. Regional differences
The app is offered in South Korea only. Its text is Korean and the weather is for Seoul. It works the same way everywhere.

6. Regulated industry and third-party material
The app is not in a regulated industry. The cat photos come from Pixabay under the Pixabay Content License, which allows use in apps without permission or attribution, and from Wikimedia Commons under CC BY, CC BY-SA, CC0 or public domain; the app shows the author, a link to the source, the license and that the photo was cropped. The quotes are short quotations from real people, each shown with the person's name; those from Korean Wikiquote (CC BY-SA 4.0) are shown with their source and license.
```

## 스크린샷

| 파일 | 칸 | 크기 |
|---|---|---|
| iphone-1.png, iphone-2.png | iPhone 6.3" (iPhone 17 Pro) | 1206×2622 |
| watch-1-json.png, watch-2-timer.png, watch-3-count.png, watch-4-photo.png | Apple Watch Series 11 (46mm) | 416×496 |
