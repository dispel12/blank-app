# ⚽️ 스포츠 토토 예측 도우미

Streamlit 기반으로 제작된 간단한 스포츠 토토 승무패 예측 도구입니다. 홈/원정 팀의 최근 득실 점수와 경기 컨디션을 입력하면 포아송 모델을 이용해 결과 확률과 추천 베팅 전략을 제공합니다. CSV 업로드 기능을 통해 여러 경기를 동시에 분석할 수도 있습니다.

## 주요 기능
- 최근 득점/실점 데이터를 바탕으로 한 기대 득점 계산
- 포아송 분포 기반 승/무/패 확률 및 배당 추정
- 베팅 성향(보수적/중립/공격적)에 따른 추천 전략 제시
- 샘플 CSV 템플릿 제공 및 일괄 예측 결과 다운로드 지원

## 로컬 실행 방법
1. 의존성 설치
   ```bash
   pip install -r requirements.txt
   ```

2. Streamlit 앱 실행
   ```bash
   streamlit run streamlit_app.py
   ```

## CSV 형식 예시
```csv
home_team,away_team,home_scored,home_conceded,away_scored,away_conceded,momentum_shift
Team A,Team B,1.8,1.2,1.5,1.3,5
Team C,Team D,2.1,1.4,1.4,1.1,-10
```
`momentum_shift` 컬럼은 선택 사항으로, 홈 팀의 추가 이점(%)을 나타냅니다.

---
> ⚠️ 본 프로그램은 교육용 참고 자료로 제공됩니다. 실제 베팅 전에는 팀 뉴스, 부상 정보 등을 반드시 확인하고, 모든 스포츠 토토 관련 법규를 준수해 주세요.
