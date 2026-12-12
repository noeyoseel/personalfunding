# wishmoa 프로토타입 v0.2 (팀 확정본, 개발 기준)

- 정리일: 2026-12-11  
- 이 폴더가 v0.2의 **원본**임. 처음 위치 `branding/prototype-v0.2/`에서 옮김(복사본 아님)  
- 용도: `/npd:develop`이 화면 기준으로 읽는 프로토타입 최종본  
  (개발 스킬은 `uiux/prototype`으로 시작하는 폴더 중 이름에 `final`이 있는 폴더를 먼저 고름)  
- 공개 주소: https://wishmoa.netlify.app/prototype/

## 들어 있는 파일

| 파일 | 내용 |
|------|------|
| `index.html` | 화면 19개를 한 파일에 담은 프로토타입. 주소 끝 `#s00` ~ `#s20`으로 화면 이동.  s06 · s12는 따로 없음  (계좌번호 등록은 05 받을 곳 안, 정정 목록은 11 내 펀딩의 끝난 상태 안에 합침) |
| `프로토타입_정합성_검토_20261211.md` | 기획 문서와 맞춘 36개 항목, 정해지지 않은 정책 D-01 ~ D-07 |
| `프로토타입_수정내역_20261211.md` | v0.1 → v0.2 바뀐 내용 |
| `프로토타입_시연_검증결과_20261211.md` | 브라우저 시연 검증 결과 TC-01 ~ TC-09 (옮기기 전 위치에서 검증함) |

- 로고는 이 폴더에 두지 않고 `../branding/wishmoa-logoA*_20261211.svg`(4종)를 그대로 씀

## 개발할 때 주의할 점

- 브랜드: 로지 코랄 #F4978E, 페이퍼 #FFF7F5, 차콜 #34312E, 딥로즈 #9E4A43, 글꼴 Pretendard + Plus Jakarta Sans,  
  사진 없음. 색 값은 `index.html` 안 `tailwind.config`에 있음  
- 시연 도구(왼쪽 패널, 모바일 화면 목록, "(시연)"이 붙은 버튼)는 시연용임. 실제 서비스에 만들지 않음  
- 친구 화면에는 선물 가격 · 목표 금액 · 남은 금액을 보이지 않음  
- FR-27(친구 화면 모인 정도 %)은 승인 전이라 넣지 않음. 설계(API `progressPercent`)와 다르므로  
  `docs/design/high-level-architecture-review.md` D6 · D7 결정에 따라 한쪽을 맞춤  
- 같은 문서의 D2 ~ D5(한 사람 한도, 남은 금액 미리 안내, 확인 금액, 수정 3회 제한)도 화면 15 · 16 · 19 · 20에 영향.  
  결정 뒤 이 프로토타입을 함께 고침  
- `flow-script.html`(2026-12-11 추가): 예시 선물 한 건을 4장 12단계로 보여 주는 시연 흐름. 오른쪽 화면은 `index.html?flow=1&scene=…`  
  장면 이름은 `index.html` 안 `SCENES` 참고. 랜딩의 '친구가 받는 초대 보기'는 `index.html?demo=invite#s15`로 들어옴  
- 2026-12-11 시연 보완: 화면 위 '시연용 · 실제 송금 없음' 표시, 예시 선물 사진(`../branding/images/`, 실제 서비스는 주인공이 올린 상품 사진),  
  주인공 화면의 '보냈어요' 알림(입금 확인 전)과 '다 받았어요' 뒤 '입금 확인 끝' 구분. 친구에게는 확인 결과를 보내지 않음(PRD FR-23)

## 공개 사이트에 다시 올릴 때

- Netlify에는 `../branding/deploy/` 폴더만 올라감. 그 안의 파일은 모두 배포용 사본임  
- 원본(랜딩 v4, 이 폴더의 `index.html` · `flow-script.html`, 예시 초대 공유 페이지)을 고친 뒤 사본을 다시 만들고 올림  

```powershell
python docs/plan/design/uiux/branding/build_deploy.py
```

```powershell
npx.cmd -y netlify-cli deploy --prod --dir "docs/plan/design/uiux/branding/deploy" --site <사이트 ID> --no-build
```

## 다른 프로토타입 폴더

- `../prototype/`, `../prototype-v2/`: 이전 팀 프로토타입(노랑 스타일). 기록용으로 그대로 둠  
- `../branding/prototype/`: wishmoa v0.1 시안
