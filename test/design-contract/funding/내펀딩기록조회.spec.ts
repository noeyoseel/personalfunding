/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-내펀딩기록조회.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   GET /api/v1/fundings (listMyFundings, D-09)
 * 변환 규칙: alt · else 분기 = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 표기: 분기(alt · else · opt · loop)는 it, 분기가 하나도 없는 구간의 기본 흐름은 test 로 구분함
 * 호출 대상: funding 서비스 직접(BASE_URL). 공개 경로는 X-Member-Id를 테스트가 붙임(Gateway 역할)
 * 시험 데이터는 환경변수로 받음. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';

const ALLOWED_STATUSES = ['OPEN', 'PAUSED', 'CLOSED_GOAL', 'CLOSED_DEADLINE'] as const;
const AMOUNT_FIELDS = [
  'targetAmount', 'totalReported', 'progressPercent', 'perPersonAmount', 'ownerContribution',
  'receiver', 'inviteUrl', 'remainingAmount',
] as const;

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

interface MyFundingItem {
  fundingId: string;
  status: string;
  giftName: string | null;
  deadlineAt: string | null;
  closedAt: string | null;
  receiptConfirmedAt: string | null;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

describe('funding - 내 펀딩 기록 조회 (내부 시퀀스) D-09 · UFR-MEM-020 · UFR-SHAR-050', () => {
  /**
   * 받음 확인을 마친 주인공은 다시 로그인하면 fundingId가 null이라 지난 펀딩으로 갈 길이 없었음(verify-po-2 M-04).
   * 주인공 화면 머리의 메뉴 -> "내 펀딩 기록"이 이 API를 부름.
   * 금액 · 받을 곳 · 초대 주소는 담지 않음. 측정 기록 · 응답 로그 없음.
   */
  describe('1. 내 펀딩 기록 조회', () => {
    it('회원 ID 헤더 없음 또는 UUID 아님 시 401 UNAUTHORIZED 반환', async () => {
      const missing = await request(BASE_URL).get('/api/v1/fundings').expect(401);
      expectError(missing, ['UNAUTHORIZED']);

      const notUuid = await request(BASE_URL)
        .get('/api/v1/fundings')
        .set('X-Member-Id', 'not-a-uuid')
        .expect(401);
      expectError(notUuid, ['UNAUTHORIZED']);
    });

    /**
     * 조회 조건: owner_member_id = 회원 ID, 작성 중(DRAFT) · 정리됨(PURGED) 제외,
     * 만든 시각 내림차순(색인 idx_funding_member_created, 잠금 없음).
     * 0건이면 items: [] 로 200. 페이지 나눔 없음.
     */
    it('회원 ID 확인 시 본인 펀딩 목록(최근 만든 순)과 200 반환 (no-store, 금액 필드 없음)', async () => {
      const res = await request(BASE_URL)
        .get('/api/v1/fundings')
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .expect(200);

      expect(res.headers['cache-control']).toContain('no-store');
      expect(res.body).toHaveProperty('items');
      expect(Array.isArray(res.body.items)).toBe(true);

      const items = res.body.items as MyFundingItem[];
      items.forEach((item) => {
        ['fundingId', 'status', 'giftName', 'deadlineAt', 'closedAt', 'receiptConfirmedAt'].forEach((field) =>
          expect(item).toHaveProperty(field),
        );
        AMOUNT_FIELDS.forEach((field) => expect(item).not.toHaveProperty(field));
        expect(item.status).not.toBe('DRAFT');
        expect(item.status).not.toBe('PURGED');
      });
    });

    /**
     * 펀딩마다 화면 기준 상태 · 끝난 시각 계산(도메인 규칙)
     * - effective_status: 진행 중인데 마감 시각이 지났으면 CLOSED_DEADLINE
     * - history_closed_at: 위 경우 종료 시각이 비어 있으면 마감 시각, 그 밖은 저장된 종료 시각(진행 중 · 멈춤은 null)
     */
    it('펀딩마다(loop) 화면 기준 상태와 끝난 시각을 계산해 반환', async () => {
      const res = await request(BASE_URL)
        .get('/api/v1/fundings')
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .expect(200);

      const now = Date.now();
      const items = res.body.items as MyFundingItem[];
      items.forEach((item) => {
        expect(ALLOWED_STATUSES).toContain(item.status);
        if (item.status === 'OPEN' || item.status === 'PAUSED') {
          expect(item.closedAt).toBeNull();
          if (item.status === 'OPEN' && item.deadlineAt) {
            expect(Date.parse(item.deadlineAt)).toBeGreaterThan(now);
          }
        } else {
          expect(item.closedAt).not.toBeNull();
        }
        if (item.receiptConfirmedAt !== null) {
          expect(['CLOSED_GOAL', 'CLOSED_DEADLINE']).toContain(item.status);
        }
      });
    });
  });
});
