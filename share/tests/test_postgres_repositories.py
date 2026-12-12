"""PostgreSQL 어댑터 통합 테스트. 로컬 DB(DB_DSN · DB_SCHEMA 환경변수)가 있을 때만 실행하며 각 테스트는 롤백함."""
import os
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import psycopg
import pytest

from app.application.models import ActivityLogEntry
from app.domain.closing_card_rules import hash_invite_token
from app.domain.photo import Photo, PhotoPurpose
from app.infrastructure.postgres_activity_log_repository import PostgresActivityLogRepository
from app.infrastructure.postgres_closing_card_repository import PostgresClosingCardRepository
from app.infrastructure.postgres_photo_repository import PostgresPhotoRepository
from tests.fakes import make_card

DSN, SCHEMA = os.environ.get("DB_DSN"), os.environ.get("DB_SCHEMA")
NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)

pytestmark = pytest.mark.skipif(not (DSN and SCHEMA), reason="DB_DSN · DB_SCHEMA 환경변수가 없어 건너뜀")


@pytest.fixture
def provider():
    """테스트마다 하나의 연결을 쓰고 끝나면 롤백해 데이터를 남기지 않음."""
    try:
        conn = psycopg.connect(DSN)
    except psycopg.OperationalError:
        pytest.skip("로컬 DB에 연결할 수 없어 건너뜀")

    @contextmanager
    def same_connection():
        yield conn

    yield same_connection
    conn.rollback()
    conn.close()


def new_key() -> str:
    return uuid.uuid4().hex + "AB"  # 34자


def new_photo(**changes) -> Photo:
    key = changes.pop("photo_key", new_key())
    values = dict(photo_key=key, storage_path=f"photos/{key}.jpg", owner_member_id=str(uuid.uuid4()),
                  purpose=PhotoPurpose.PURCHASE, width=800, height=600, byte_size=1000, uploaded_at=NOW)
    values.update(changes)
    return Photo(**values)


def test_photo_roundtrip_link_unlink_delete(provider):
    repo = PostgresPhotoRepository(provider, SCHEMA)
    photo = new_photo()
    repo.add(photo)
    assert repo.find_by_key(photo.photo_key) == photo
    funding_id = str(uuid.uuid4())
    repo.link_to_funding(photo.photo_key, funding_id, NOW + timedelta(hours=1))
    linked = repo.find_by_key(photo.photo_key)
    assert linked.funding_id == funding_id and linked.linked_at == NOW + timedelta(hours=1)
    repo.unlink(photo.photo_key)
    assert repo.find_by_key(photo.photo_key).funding_id is None
    repo.delete(photo.photo_key)
    repo.delete(photo.photo_key)  # 없어도 오류 없음
    assert repo.find_by_key(photo.photo_key) is None


def test_lock_active_batch_uses_keyset_paging(provider):
    repo = PostgresPhotoRepository(provider, SCHEMA)
    prefix = uuid.uuid4().hex[:8]
    keys = sorted(f"{prefix}{i:014d}" for i in range(3))
    for key in keys:
        repo.add(new_photo(photo_key=key))
    first = [p.photo_key for p in repo.lock_active_batch(f"{prefix}", 2)]
    second = [p.photo_key for p in repo.lock_active_batch(first[-1], 2)]
    assert first == keys[:2] and second[:1] == keys[2:]


def test_card_upsert_returns_previous_photo_key_and_finds_by_hash(provider):
    photos, cards = PostgresPhotoRepository(provider, SCHEMA), PostgresClosingCardRepository(provider, SCHEMA)
    first_photo, second_photo = new_photo(), new_photo()
    photos.add(first_photo)
    photos.add(second_photo)
    funding_id, token = str(uuid.uuid4()), uuid.uuid4().hex
    assert cards.upsert(make_card(funding_id, first_photo.photo_key, token)) is None
    replaced = make_card(funding_id, second_photo.photo_key, token, phrase_id="THX-02")
    assert cards.upsert(replaced) == first_photo.photo_key
    found = cards.find_by_invite_token_hash(hash_invite_token(token))
    assert (found.funding_id, found.photo_key, found.phrase_id) == (funding_id, second_photo.photo_key, "THX-02")
    assert cards.find_by_invite_token_hash(hash_invite_token("other" * 5)) is None
    assert funding_id in cards.list_funding_ids(None, 10000)
    cards.delete(funding_id)
    cards.delete(funding_id)
    assert cards.find_by_invite_token_hash(hash_invite_token(token)) is None


def test_deleting_photo_sets_card_photo_key_to_null(provider):
    photos, cards = PostgresPhotoRepository(provider, SCHEMA), PostgresClosingCardRepository(provider, SCHEMA)
    photo = new_photo()
    photos.add(photo)
    funding_id, token = str(uuid.uuid4()), uuid.uuid4().hex
    cards.upsert(make_card(funding_id, photo.photo_key, token))
    photos.delete(photo.photo_key)
    assert cards.find_by_invite_token_hash(hash_invite_token(token)).photo_key is None


def test_activity_log_append(provider):
    repo = PostgresActivityLogRepository(provider, SCHEMA)
    repo.append(ActivityLogEntry("share_sent", NOW, str(uuid.uuid4()), "INVITE", "KAKAO", None))
    repo.append(ActivityLogEntry("closing_card_saved", NOW, None, None, None, Decimal("1.5")))
