"""받을 곳 암호화 어댑터(EXT-03): KMS 데이터 키 + AES-256-GCM 봉투 암호화.

저장 형식: "v1.<암호화된 데이터 키>.<nonce>.<암호문>"(각 부분은 URL 안전 base64).
평문 데이터 키는 메모리에서만 쓰고 저장하지 않음.
"""

import base64
import os
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.application.ports import KeyCipherPort, StorageError

FORMAT_VERSION = "v1"  # 저장 형식 버전. 형식을 바꾸면 올림
NONCE_BYTES = 12  # AES-GCM 표준 nonce 길이
ENCRYPTION_CONTEXT = {"purpose": "wishmoa-receiver"}  # KMS 감사 · 용도 제한용 문맥(비밀 아님)


def _b64(data: bytes) -> str:
    """바이트를 URL 안전 base64 문자열로 바꿈(구분자 "."과 겹치지 않음)."""
    return base64.urlsafe_b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    """URL 안전 base64 문자열을 바이트로 되돌림."""
    return base64.urlsafe_b64decode(text.encode("ascii"))


class KeyManagementCipher(KeyCipherPort):
    """KeyCipherPort 구현. KMS 클라이언트는 bootstrap이 만들어 넣어 줌."""

    def __init__(self, kms_client: Any, key_id: str):
        self._kms = kms_client
        self._key_id = key_id

    def encrypt(self, plain_text: str) -> str:
        """평문을 새 데이터 키로 암호화하고, 암호화된 데이터 키와 함께 저장 문자열로 반환함.

        예외: KMS 호출 실패 시 StorageError.
        """
        try:
            issued = self._kms.generate_data_key(
                KeyId=self._key_id, KeySpec="AES_256", EncryptionContext=ENCRYPTION_CONTEXT
            )
        except (BotoCoreError, ClientError) as error:
            raise StorageError("KMS 데이터 키 발급 실패") from error
        nonce = os.urandom(NONCE_BYTES)
        sealed = AESGCM(issued["Plaintext"]).encrypt(nonce, plain_text.encode("utf-8"), None)
        return ".".join([FORMAT_VERSION, _b64(issued["CiphertextBlob"]), _b64(nonce), _b64(sealed)])

    def decrypt(self, cipher_text: str) -> str:
        """encrypt 결과를 복호화함.

        예외: 형식 오류 · 변조 · KMS 호출 실패 시 StorageError.
        """
        parts = cipher_text.split(".")
        if len(parts) != 4 or parts[0] != FORMAT_VERSION:
            raise StorageError("암호문 형식 오류")
        try:
            key = self._kms.decrypt(CiphertextBlob=_unb64(parts[1]), EncryptionContext=ENCRYPTION_CONTEXT)["Plaintext"]
            return AESGCM(key).decrypt(_unb64(parts[2]), _unb64(parts[3]), None).decode("utf-8")
        except (BotoCoreError, ClientError, InvalidTag, ValueError) as error:
            raise StorageError("복호화 실패") from error
