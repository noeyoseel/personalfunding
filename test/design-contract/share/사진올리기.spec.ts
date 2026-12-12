/**
 * 원본 시퀀스: docs/design/sequence/inner/share-사진올리기.puml
 * API 명세: docs/design/api/share-api.yaml (POST /api/v1/share/photos)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 전제: 객체 저장소(E)는 테스트 대역 또는 로컬 대체. 사진 파일은 Step 4에서 실제 이미지 픽스처로 교체함.
 * 규칙: 메모리 안에서만 처리하고 원본은 저장하지 않음. 숨은 정보(EXIF GPS · 기기 정보) 전부 제거,
 *       긴 변 1280px 이하, JPEG 품질 85로 다시 저장. 처리 시간 제한 10초. 사진 키는 무작위 128비트 이상.
 * 규칙: 크기 상한은 설정값(안: 10MB). 허용 형식 JPEG · PNG · HEIC · WEBP.
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const BASE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const PHOTOS_PATH = '/api/v1/share/photos';
const MAX_BYTES = 10 * 1024 * 1024;

// 픽스처: 실제 구현 검증 때는 GPS EXIF가 들어 있는 실제 JPEG 파일로 바꿈
const jpegFixture = () => Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0x00, 0x10, 0x4a, 0x46, 0x49, 0x46, 0x00]);

const upload = () => request(BASE_URL).post(PHOTOS_PATH).set('X-Member-Id', randomUUID());

describe('share - 사진 올리기 · 숨은 정보 제거 · 크기 줄임 (UFR-FUND-010 사진 부분, UFR-SHAR-040, NFR-23)', () => {
  describe('요청 검증', () => {
    it('파일 개수 · purpose 값 오류 시 422 INVALID_PHOTO_REQUEST 반환', async () => {
      const res = await upload().field('purpose', 'UNKNOWN').expect(422);

      expect(res.body).toHaveProperty('code', 'INVALID_PHOTO_REQUEST');
    });

    it('크기 상한 초과 시 413 PHOTO_TOO_LARGE 반환', async () => {
      const res = await upload()
        .field('purpose', 'GIFT')
        .attach('file', Buffer.alloc(MAX_BYTES + 1), { filename: 'big.jpg', contentType: 'image/jpeg' })
        .expect(413);

      expect(res.body).toHaveProperty('code', 'PHOTO_TOO_LARGE');
    });

    it('선언된 형식이 허용 목록 밖이거나 multipart가 아니면 415 UNSUPPORTED_MEDIA_TYPE 반환', async () => {
      const res = await upload()
        .field('purpose', 'GIFT')
        .attach('file', Buffer.from('plain text'), { filename: 'a.txt', contentType: 'text/plain' })
        .expect(415);

      expect(res.body).toHaveProperty('code', 'UNSUPPORTED_MEDIA_TYPE');
    });

    describe('검증 통과 - 메모리 안 처리 (원본 미저장)', () => {
      it('검증 통과 시 사진 처리 단계로 진행해 서버 오류 없이 응답', async () => {
        const res = await upload()
          .field('purpose', 'GIFT')
          .attach('file', jpegFixture(), { filename: 'gift.jpg', contentType: 'image/jpeg' });

        expect(res.status).toBeLessThan(500);
      });

      it('실제 형식 불일치 · 깨진 파일 · 처리 시간 초과 시 422 UNSUPPORTED_PHOTO 반환', async () => {
        // JPEG라고 선언했지만 실제 내용은 텍스트
        const res = await upload()
          .field('purpose', 'GIFT')
          .attach('file', Buffer.from('not-an-image'), { filename: 'fake.jpg', contentType: 'image/jpeg' })
          .expect(422);

        expect(res.body).toHaveProperty('code', 'UNSUPPORTED_PHOTO');
      });

      it('처리 성공 시 201 {photoKey, url, width, height} 반환', async () => {
        const res = await upload()
          .field('purpose', 'PURCHASE')
          .attach('file', jpegFixture(), { filename: 'purchase.jpg', contentType: 'image/jpeg' })
          .expect(201);

        expect(typeof res.body.photoKey).toBe('string');
        expect(res.body.photoKey.length).toBeGreaterThanOrEqual(22); // 128비트 이상 URL 안전 문자열
        expect(typeof res.body.url).toBe('string');
        expect(Number.isInteger(res.body.width)).toBe(true);
        expect(Number.isInteger(res.body.height)).toBe(true);
        expect(Math.max(res.body.width, res.body.height)).toBeLessThanOrEqual(1280);
        // 저장된 객체에서 GPS · 기기 정보 EXIF가 없어야 하고, 사진 메타의 펀딩 ID는 비어 있음(아직 연결 안 됨)
      });
    });
  });
});
