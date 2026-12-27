# kittyson 개인정보 처리방침

시행일: 2026년 12월 26일

kittyson은 계정이 없고, 개인정보를 모으지 않습니다.

## 앱이 모으지 않는 것

- 이름, 이메일, 전화번호 같은 개인정보를 묻지 않습니다. 로그인도 없습니다.
- 위치를 쓰지 않습니다. 날씨는 서버에 정해 둔 한 곳(서울)의 날씨입니다.
- 광고, 분석 도구, 추적 도구가 없습니다.

## 기기에 남는 것

숫자 세기의 숫자, 타이머 시간, 마지막으로 낸 평가, 마지막으로 받은 고양이 사진과 JSON은 기기에 저장합니다. 평가를 뺀 나머지는 서버로 보내지 않습니다. 앱을 지우면 함께 지워집니다.

## 서버에 남는 것

앱은 고양이 사진과 JSON을 받으려고 kittyson 서버(`kit-son.site`)에 요청을 보냅니다. 이때 다른 웹 서버와 마찬가지로 요청한 IP 주소, 시각, 주소가 서버의 접속 기록에 남습니다.

고양이나 명언에 좋아요나 별로예요를 누르면 그 평가를 서버로 보냅니다.

- 보내는 것은 무엇을(고양이 또는 명언), 어느 날 것을, 어떻게 평가했는지와 임의의 번호 하나뿐입니다. 이름, 계정, 기기를 알아볼 수 있는 값은 보내지 않습니다.
- 임의의 번호는 같은 기기의 평가를 두 번 세지 않으려고 씁니다. 앱이 고양이와 명언마다 날마다 새로 만들기 때문에, 다른 날의 평가와 이어지지 않습니다.
- 서버는 평가를 임의의 번호와 함께 날짜별로 저장하고, 날마다 센 합계를 다음 고양이와 명언을 고르는 데 씁니다. 평가 내용은 접속 기록에 남지 않습니다.
- 누르지 않으면 아무것도 보내지 않습니다.

접속 기록은 이렇게 다룹니다.

- 접속 기록은 서버를 운영하고 문제를 찾는 데만 씁니다.
- 누구인지 알아내는 데 쓰지 않고, 다른 곳에 팔거나 넘기지 않습니다.
- 요청은 Cloudflare를 거쳐 서버에 닿으므로 Cloudflare도 같은 정보를 처리합니다.

## 사진과 명언

고양이 사진은 Pixabay와 Wikimedia Commons에서 가져오고, 명언은 Claude가 고르거나 위키인용집에서 가져옵니다. 서버가 하루에 한 번 고르며, 이때 쓰는 것은 위의 평가 합계뿐이고 개인을 알아볼 수 있는 정보는 쓰지 않습니다.

## 문의

[GitHub 이슈](https://github.com/ghkdgus29/kittyson/issues)에 남겨 주세요.

---

# kittyson Privacy Policy

Effective: December 26, 2026

kittyson has no accounts and does not collect personal information.

- **Not collected:** no name, email or phone number, no sign-in, no location (the weather is for one fixed place set on the server, Seoul), no ads, no analytics, no tracking.
- **Kept on your device:** the counter value, timer durations, your last rating, and the last cat photo and JSON received. Apart from the rating they are never sent to the server, and all are removed when you delete the app.
- **Kept on the server:** the app requests the cat photo and JSON from the kittyson server (`kit-son.site`). As with any web server, the access log records the requesting IP address, the time and the path. The log is used only to run the server and find problems. It is not used to identify anyone and is not sold or shared. Requests pass through Cloudflare, which processes the same information.
- **Ratings:** if you tap thumbs up or down on a cat or a quote, the app sends which of the two it was, its day, your rating and a random number. No name, account or device identifier is sent. The random number keeps one device from being counted twice. The app makes a new one for every cat and every quote, so ratings of different days cannot be linked. The server stores each rating with its random number, by day, and uses the daily totals to pick later cats and quotes. Ratings do not appear in the access log. Nothing is sent unless you tap.
- **Photos and quotes:** cat photos come from Pixabay and Wikimedia Commons. Quotes are picked by Claude or taken from Korean Wikiquote. The server picks once a day, using the rating totals above and no personal information.

Contact: [GitHub issues](https://github.com/ghkdgus29/kittyson/issues)
