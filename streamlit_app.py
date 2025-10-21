import csv
import io
import math
from typing import Dict, List, Tuple

import streamlit as st

st.set_page_config(
    page_title="스포츠 토토 예측 도우미",
    page_icon="⚽",
    layout="wide",
)


def poisson_probability(k: int, lam: float) -> float:
    """Return the probability of k events under a Poisson distribution."""
    if lam <= 0:
        return 0.0
    return math.exp(-lam) * lam**k / math.factorial(k)


def safe_ratio(value: float, reference: float) -> float:
    """Return a ratio that avoids division by zero."""
    reference = max(reference, 1e-6)
    value = max(value, 1e-6)
    return value / reference


def calculate_expected_goals(
    league_avg_goals: float,
    home_scored: float,
    home_conceded: float,
    away_scored: float,
    away_conceded: float,
    home_advantage: float,
    momentum_shift: float,
) -> Tuple[float, float]:
    """Estimate expected goals for both teams using simple strength ratios."""
    base_team_avg = max(league_avg_goals / 2, 0.1)

    home_attack_ratio = safe_ratio(home_scored, base_team_avg)
    away_def_ratio = safe_ratio(away_conceded, base_team_avg)

    away_attack_ratio = safe_ratio(away_scored, base_team_avg)
    home_def_ratio = safe_ratio(home_conceded, base_team_avg)

    home_expected = base_team_avg * home_attack_ratio * away_def_ratio
    away_expected = base_team_avg * away_attack_ratio * home_def_ratio

    home_expected *= home_advantage * momentum_shift
    away_expected /= max(home_advantage * momentum_shift, 1e-6)

    return home_expected, away_expected


def goal_probability_grid(
    home_expected: float, away_expected: float, max_goals: int
) -> Tuple[List[float], List[float], List[List[float]]]:
    """Return Poisson goal probabilities for each team and the joint grid."""
    home_distribution = [poisson_probability(i, home_expected) for i in range(max_goals + 1)]
    away_distribution = [poisson_probability(i, away_expected) for i in range(max_goals + 1)]

    grid = [
        [home_distribution[h] * away_distribution[a] for a in range(max_goals + 1)]
        for h in range(max_goals + 1)
    ]

    return home_distribution, away_distribution, grid


def summarise_outcomes(grid: List[List[float]]) -> Dict[str, float]:
    home_win = 0.0
    draw = 0.0
    away_win = 0.0

    for h, row in enumerate(grid):
        for a, prob in enumerate(row):
            if h > a:
                home_win += prob
            elif h == a:
                draw += prob
            else:
                away_win += prob

    total = home_win + draw + away_win
    if total == 0:
        return {"home": 0.0, "draw": 0.0, "away": 0.0, "total": 0.0}

    return {
        "home": home_win,
        "draw": draw,
        "away": away_win,
        "total": total,
    }


def format_probability(prob: float) -> str:
    return f"{prob * 100:,.1f}%"


def implied_odds(prob: float) -> str:
    if prob <= 0:
        return "-"
    return f"{1/prob:,.2f}"


def recommend_pick(outcomes: Dict[str, float], risk_profile: str) -> Dict[str, str]:
    single_options = {
        "1": outcomes.get("home", 0.0),
        "0": outcomes.get("draw", 0.0),
        "2": outcomes.get("away", 0.0),
    }
    best_single_code = max(single_options, key=single_options.get)
    best_single_prob = single_options[best_single_code]

    recommendation = {
        "primary": best_single_code,
        "primary_prob": best_single_prob,
        "detail": "가장 높은 단일 확률의 결과입니다.",
    }

    double_chance = {
        "1X": single_options["1"] + single_options["0"],
        "12": single_options["1"] + single_options["2"],
        "X2": single_options["0"] + single_options["2"],
    }
    best_double = max(double_chance, key=double_chance.get)

    if risk_profile == "보수적":
        recommendation.update(
            {
                "alternative": best_double,
                "alternative_prob": double_chance[best_double],
                "detail": "보수적 성향이므로 확률이 높은 더블찬스를 권장합니다.",
            }
        )
    elif risk_profile == "공격적":
        recommendation.update(
            {
                "detail": "고배당을 노리는 공격적 성향이므로 단일 픽을 유지합니다.",
            }
        )
    else:
        # 중립: 단일 픽과 가장 높은 더블찬스를 함께 제시
        recommendation.update(
            {
                "alternative": best_double,
                "alternative_prob": double_chance[best_double],
                "detail": "중립 성향 - 단일 픽과 안정적인 더블찬스 모두 참고하세요.",
            }
        )

    return recommendation


def top_scorelines(
    grid: List[List[float]], max_goals: int, top_n: int = 6
) -> List[Tuple[str, float]]:
    entries: List[Tuple[str, float]] = []
    for h in range(max_goals + 1):
        for a in range(max_goals + 1):
            prob = grid[h][a]
            if prob <= 0:
                continue
            entries.append((f"{h}-{a}", prob))

    entries.sort(key=lambda item: item[1], reverse=True)
    return entries[:top_n]


def csv_template() -> str:
    return """home_team,away_team,home_scored,home_conceded,away_scored,away_conceded,momentum_shift
Team A,Team B,1.8,1.2,1.5,1.3,5
Team C,Team D,2.1,1.4,1.4,1.1,-10
"""


def parse_batch_rows(
    content: str,
    league_avg_goals: float,
    home_advantage: float,
    max_goals: int,
) -> Tuple[List[Dict[str, str]], List[str]]:
    reader = csv.DictReader(io.StringIO(content))
    required_columns = {
        "home_team",
        "away_team",
        "home_scored",
        "home_conceded",
        "away_scored",
        "away_conceded",
    }
    errors: List[str] = []
    if reader.fieldnames is None:
        return [], ["CSV 헤더를 찾을 수 없습니다. 첫 줄에 헤더를 포함해주세요."]

    missing = required_columns.difference(reader.fieldnames)
    if missing:
        return [], [f"필수 컬럼 누락: {', '.join(sorted(missing))}"]

    results: List[Dict[str, str]] = []
    for idx, row in enumerate(reader, start=1):
        try:
            home_scored = float(row["home_scored"])
            home_conceded = float(row["home_conceded"])
            away_scored = float(row["away_scored"])
            away_conceded = float(row["away_conceded"])
            momentum = float(row.get("momentum_shift", 0.0))
        except ValueError as exc:  # pragma: no cover - Streamlit runtime
            errors.append(f"{idx}행 숫자 변환 오류: {exc}")
            continue

        momentum_factor = 1.0 + (momentum / 100.0)
        home_expected, away_expected = calculate_expected_goals(
            league_avg_goals,
            home_scored,
            home_conceded,
            away_scored,
            away_conceded,
            home_advantage,
            momentum_factor,
        )
        _, _, grid = goal_probability_grid(home_expected, away_expected, max_goals)
        outcomes = summarise_outcomes(grid)

        rec = recommend_pick(outcomes, "중립")

        results.append(
            {
                "홈 팀": row["home_team"],
                "원정 팀": row["away_team"],
                "홈 득점 기대값": f"{home_expected:.2f}",
                "원정 득점 기대값": f"{away_expected:.2f}",
                "승": format_probability(outcomes["home"]),
                "무": format_probability(outcomes["draw"]),
                "패": format_probability(outcomes["away"]),
                "추천 픽": rec["primary"],
                "추천 확률": format_probability(rec["primary_prob"]),
            }
        )

    return results, errors


def render_probability_matrix(grid: List[List[float]]) -> List[Dict[str, str]]:
    matrix: List[Dict[str, str]] = []
    for h, row in enumerate(grid):
        row_dict: Dict[str, str] = {"홈 득점": str(h)}
        for a, prob in enumerate(row):
            row_dict[f"원정 {a}득점"] = f"{prob * 100:.2f}%"
        matrix.append(row_dict)
    return matrix


st.title("⚽️ 스포츠 토토 예측 도우미")
st.markdown(
    """
    최근 경기 데이터를 기반으로 간단한 포아송 모델을 이용해 **승무패 확률**과
    **추천 베팅 전략**을 살펴보세요. 입력값은 사용자가 보유한 인사이트에 맞게 조정할 수 있습니다.
    """
)

with st.sidebar:
    st.header("모델 설정")
    league_avg_goals = st.slider("리그 평균 득점 (경기당)", 1.6, 3.8, 2.6, 0.1)
    home_advantage = st.slider("홈 어드밴티지 배율", 1.0, 1.4, 1.12, 0.01)
    max_goals = st.slider("포아송 계산 최대 득점", 6, 12, 8)
    risk_profile = st.selectbox("베팅 성향", ["보수적", "중립", "공격적"], index=1)
    st.markdown(
        "포아송 분포는 무한대를 가정하지만, 계산 효율을 위해 상단 슬라이더의 범위까지만 고려합니다."
    )

st.subheader("1. 단일 경기 예측")
st.caption("팀별 최근 득점/실점 평균을 입력하면 예상 득점과 확률을 제공합니다.")

with st.form("single_match"):
    col_home, col_away = st.columns(2)
    home_team = col_home.text_input("홈 팀", "홈 팀")
    away_team = col_away.text_input("원정 팀", "원정 팀")

    home_scored = col_home.slider("홈팀 최근 평균 득점", 0.0, 4.5, 1.8, 0.1)
    home_conceded = col_home.slider("홈팀 최근 평균 실점", 0.0, 4.5, 1.2, 0.1)

    away_scored = col_away.slider("원정팀 최근 평균 득점", 0.0, 4.5, 1.4, 0.1)
    away_conceded = col_away.slider("원정팀 최근 평균 실점", 0.0, 4.5, 1.3, 0.1)

    momentum_percent = st.slider("홈팀 추가 이점 (최근 흐름/부상 등, %)", -25, 25, 5)
    submitted = st.form_submit_button("예측 실행")

if submitted:
    momentum_factor = 1.0 + (momentum_percent / 100.0)
    home_expected, away_expected = calculate_expected_goals(
        league_avg_goals,
        home_scored,
        home_conceded,
        away_scored,
        away_conceded,
        home_advantage,
        momentum_factor,
    )

    home_dist, away_dist, grid = goal_probability_grid(home_expected, away_expected, max_goals)
    outcomes = summarise_outcomes(grid)
    recommendation = recommend_pick(outcomes, risk_profile)
    coverage = sum(home_dist) * sum(away_dist)
    uncaptured = max(0.0, 1.0 - coverage)

    st.markdown("---")
    st.subheader(f"{home_team} vs {away_team} 결과 예측")
    st.write(
        f"예상 득점: **{home_team} {home_expected:.2f}골**, **{away_team} {away_expected:.2f}골**"
    )
    st.caption(
        f"포아송 분포 누적 확률 커버리지: {coverage * 100:.2f}% (나머지는 {uncaptured * 100:.2f}% 확률로 {max_goals}+ 득점 시나리오)"
    )

    prob_cols = st.columns(3)
    prob_cols[0].metric("홈 승리", format_probability(outcomes["home"]), delta=f"배당 {implied_odds(outcomes['home'])}")
    prob_cols[1].metric("무승부", format_probability(outcomes["draw"]), delta=f"배당 {implied_odds(outcomes['draw'])}")
    prob_cols[2].metric("원정 승리", format_probability(outcomes["away"]), delta=f"배당 {implied_odds(outcomes['away'])}")

    st.subheader("추천 베팅 전략")
    st.markdown(
        f"**기본 픽:** {recommendation['primary']} ({format_probability(recommendation['primary_prob'])}, 배당 {implied_odds(recommendation['primary_prob'])})"
    )
    st.write(recommendation["detail"])
    if "alternative" in recommendation:
        st.markdown(
            f"**대안 선택:** {recommendation['alternative']} ({format_probability(recommendation['alternative_prob'])}, 배당 {implied_odds(recommendation['alternative_prob'])})"
        )

    st.subheader("주요 예상 스코어")
    scores = top_scorelines(grid, max_goals)
    st.table(
        {
            "스코어": [score for score, _ in scores],
            "확률": [format_probability(prob) for _, prob in scores],
        }
    )

    st.subheader("확률 매트릭스")
    matrix = render_probability_matrix(grid)
    st.dataframe(matrix, use_container_width=True)

    st.info(
        "모델은 단순화된 통계 기반 예측입니다. 실제 경기에 앞서 팀 뉴스, 전술 변화, 일정 등을 반드시 확인하세요!"
    )

st.markdown("---")
st.subheader("2. 여러 경기 일괄 예측")
st.caption(
    "CSV 파일을 업로드하여 여러 경기를 동시에 분석할 수 있습니다. momentum_shift 컬럼은 선택 사항이며 %% 단위입니다."
)

sample_col, upload_col = st.columns([1, 2])
with sample_col:
    st.download_button(
        "샘플 CSV 다운로드",
        data=csv_template(),
        file_name="sports_toto_sample.csv",
        mime="text/csv",
    )

with upload_col:
    uploaded_file = st.file_uploader("CSV 업로드", type="csv")

if uploaded_file is not None:
    content = uploaded_file.getvalue().decode("utf-8")
    batch_results, batch_errors = parse_batch_rows(
        content,
        league_avg_goals,
        home_advantage,
        max_goals,
    )

    if batch_errors:
        for error in batch_errors:
            st.error(error)

    if batch_results:
        st.success(f"{len(batch_results)}개의 경기를 분석했습니다.")
        st.dataframe(batch_results, use_container_width=True)

        output_buffer = io.StringIO()
        writer = csv.DictWriter(output_buffer, fieldnames=batch_results[0].keys())
        writer.writeheader()
        writer.writerows(batch_results)

        st.download_button(
            "결과 CSV 다운로드",
            data=output_buffer.getvalue(),
            file_name="sports_toto_predictions.csv",
            mime="text/csv",
        )

st.markdown("---")
st.caption(
    "해당 도구는 교육 목적의 참고 자료입니다. 실제 베팅 책임은 사용자에게 있으며, 모든 스포츠 토토 규정을 준수해주세요."
)
