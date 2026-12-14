# LibreOffice 기반 HWP / HWPX → PDF 모바일 뷰어 서버

GitHub와 Render(Docker 무료 플랜)에 배포해 스마트폰에서 한글 문서를 원본 양식 그대로 PDF로 변환·열람할 수 있는 웹앱입니다.

## 포함된 파일
- `Dockerfile` : Debian + LibreOffice + H2Orestart 확장 + 한글 글꼴(나눔/본고딕) + Python 환경
- `main.py` : FastAPI PDF 변환 서버 (변환 직후 서버 내 임시 파일 즉시 삭제)
- `requirements.txt` : Python 패키지 목록
- `render.yaml` : Render 배포 설정
- `static/index.html` : 모바일 전용 PDF.js 뷰어 및 PWA(홈 화면 추가 / 공유하기 연동)

## Render 배포 요약
1. 이 폴더의 모든 파일을 새 GitHub 저장소에 올립니다.
2. Render 대시보드에서 **New + → Web Service**를 선택하고 해당 GitHub 저장소를 연결합니다.
3. Runtime이 **Docker**로 자동 인식되면 Instance Type을 **Free**로 선택하고 **Create Web Service**를 누릅니다.
4. 배포 완료 후 발급된 `https://xxx.onrender.com` 주소로 폰 브라우저에서 접속해 사용합니다.
