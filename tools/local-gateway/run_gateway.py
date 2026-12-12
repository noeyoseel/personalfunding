"""로컬 개발 프록시 실행 스크립트. 설정은 환경변수로 받음(local_gateway/settings.py 참고)."""
from local_gateway.server import main

if __name__ == "__main__":
    main()
