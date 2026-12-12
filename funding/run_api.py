"""funding API 서버 실행 스크립트."""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.presentation.api:create_app",
        factory=True,
        host="0.0.0.0",
        port=int(os.getenv("SERVER_PORT", "8080")),  # SERVER_PORT, 기본값은 컨테이너 포트이고 로컬 8082은 루트 .env로 지정
    )
