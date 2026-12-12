/**
 * 원본 시퀀스: docs/design/sequence/inner/share-공유기록저장.puml
 * API 명세: docs/design/api/share-api.yaml (POST /api/v1/share/events)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 규칙: 측정 기록(event_name=share_sent)에 이름 · 연락처 · 계좌번호 · 링크 · 회원 ID를 넣지 않음(펀딩 단위 기록).
 * 규칙: 펀딩 소유 확인(S2)은 하지 않음. 남용은 Gateway 요청 횟수 제한으로 막음.
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const BASE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const EVENTS_PATH = '/api/v1/share/events';

const post = (body: Record<string, unknown>) =>
  request(BASE_URL).post(EVENTS_PATH).set('X-Member-Id', randomUUID()).send(body);

describe('share - 공유 기록 저장 (UFR-SHAR-020 · 030 · 050 지표, NFR-21)', () => {
  describe('요청 검증', () => {
    it('필수 값 누락 · 형식 오류 시 422 VALIDATION_FAILED 반환', async () => {
      const res = await post({ fundingId: 'not-a-uuid', shareType: 'INVITE' }).expect(422);

      expect(res.body).toHaveProperty('code', 'VALIDATION_FAILED');
    });

    it('허용하지 않는 shareType · channel 값 시 422 INVALID_SHARE_EVENT 반환', async () => {
      const res = await post({ fundingId: randomUUID(), shareType: 'UNKNOWN_TYPE', channel: 'FAX' }).expect(422);

      expect(res.body).toHaveProperty('code', 'INVALID_SHARE_EVENT');
    });

    it('검증 통과 시 202 Accepted를 반환하고 응답 본문에 개인정보 필드가 없음', async () => {
      const res = await post({ fundingId: randomUUID(), shareType: 'INVITE', channel: 'KAKAO' }).expect(202);

      expect(res.body).not.toHaveProperty('memberId');
      expect(res.body).not.toHaveProperty('name');
      // 저장 확인: share 스키마 activity_log에 event_name=share_sent, step=INVITE, choice=KAKAO, amount 비어 있음
    });
  });
});
