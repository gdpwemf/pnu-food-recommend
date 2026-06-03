import os
import sys
import subprocess

if os.environ.get("RUNNING_IN_STREAMLIT") != "1":
    env = os.environ.copy()
    env["RUNNING_IN_STREAMLIT"] = "1"

    subprocess.Popen([
        sys.executable,
        "-m",
        "streamlit",
        "run",
        os.path.abspath(__file__)
    ], env=env)

    raise SystemExit


import streamlit as st
import requests
import pandas as pd
import matplotlib.pyplot as plt
import re
import time


# =========================
# API 키 입력
# =========================

KAKAO_REST_API_KEY = st.secrets["KAKAO_REST_API_KEY"]
NAVER_CLIENT_ID = st.secrets["NAVER_CLIENT_ID"]
NAVER_CLIENT_SECRET = st.secrets["NAVER_CLIENT_SECRET"]


# =========================
# 기본 설정
# =========================

st.set_page_config(
    page_title="부산대 점심 뭐 먹지?",
    page_icon="🍽️",
    layout="wide"
)

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False


# =========================
# CSS 디자인
# =========================

st.markdown("""
<style>
.main {
    background-color: #fafafa;
}

.hero {
    padding: 38px 42px;
    border-radius: 28px;
    background: linear-gradient(135deg, #ff7a59 0%, #ffb347 100%);
    color: white;
    margin-bottom: 28px;
    box-shadow: 0 12px 30px rgba(255, 122, 89, 0.25);
}

.hero h1 {
    font-size: 42px;
    margin-bottom: 8px;
}

.hero p {
    font-size: 18px;
    opacity: 0.95;
}

.search-box {
    background: white;
    padding: 26px;
    border-radius: 24px;
    box-shadow: 0 8px 25px rgba(0,0,0,0.06);
    margin-bottom: 24px;
}

.card {
    background: white;
    padding: 24px;
    border-radius: 24px;
    box-shadow: 0 8px 26px rgba(0,0,0,0.07);
    margin-bottom: 18px;
    border: 1px solid #f1f1f1;
}

.rank-badge {
    display: inline-block;
    padding: 7px 13px;
    border-radius: 999px;
    background: #ff7a59;
    color: white;
    font-weight: 700;
    font-size: 15px;
    margin-bottom: 10px;
}

.food-title {
    font-size: 26px;
    font-weight: 800;
    color: #222;
    margin-bottom: 8px;
}

.info-line {
    font-size: 15px;
    color: #555;
    margin: 5px 0;
}

.score-box {
    background: #fff4ed;
    color: #e85d3f;
    padding: 10px 14px;
    border-radius: 14px;
    font-weight: 700;
    display: inline-block;
    margin-top: 8px;
}

.reason-box {
    background: #f8f8f8;
    padding: 14px 16px;
    border-radius: 16px;
    margin-top: 13px;
    color: #444;
}

.random-box {
    background: linear-gradient(135deg, #2f80ed 0%, #56ccf2 100%);
    color: white;
    padding: 24px;
    border-radius: 24px;
    font-size: 24px;
    font-weight: 800;
    text-align: center;
    box-shadow: 0 10px 25px rgba(47,128,237,0.25);
}

.small-caption {
    color: #777;
    font-size: 13px;
}

a {
    text-decoration: none;
}

.stButton button {
    width: 100%;
    height: 52px;
    border-radius: 16px;
    background: linear-gradient(135deg, #ff7a59 0%, #ffb347 100%);
    color: white;
    font-size: 18px;
    font-weight: 800;
    border: none;
}

.stButton button:hover {
    color: white;
    border: none;
    transform: translateY(-1px);
}
</style>
""", unsafe_allow_html=True)


# =========================
# 함수
# =========================

def check_api_keys():
    if "여기에" in KAKAO_REST_API_KEY:
        st.error("카카오 REST API 키를 입력해야 합니다.")
        st.stop()

    if "여기에" in NAVER_CLIENT_ID:
        st.error("네이버 Client ID를 입력해야 합니다.")
        st.stop()

    if "여기에" in NAVER_CLIENT_SECRET:
        st.error("네이버 Client Secret을 입력해야 합니다.")
        st.stop()


def clean_html(text):
    text = re.sub("<.*?>", "", text)
    text = text.replace("&quot;", '"')
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    return text


def make_search_keywords(food_type, situation):
    base_keywords = {
        "상관없음": ["부산대 맛집", "부산대 밥집", "부산대 점심"],
        "한식": ["부산대 한식", "부산대 밥집", "부산대 국밥", "부산대 찌개"],
        "일식": ["부산대 일식", "부산대 라멘", "부산대 돈까스", "부산대 초밥"],
        "중식": ["부산대 중식", "부산대 중국집", "부산대 짜장면", "부산대 짬뽕", "부산대 마라탕"],
        "양식": ["부산대 양식", "부산대 파스타", "부산대 피자", "부산대 브런치"],
        "분식": ["부산대 분식", "부산대 떡볶이", "부산대 김밥"],
        "고기": ["부산대 고기", "부산대 삼겹살", "부산대 고깃집", "부산대 갈비"]
    }

    situation_word = {
        "점심": "점심",
        "혼밥": "혼밥",
        "친구와 식사": "맛집",
        "든든한 한 끼": "밥집"
    }

    keywords = base_keywords.get(food_type, ["부산대 맛집"])
    word = situation_word.get(situation, "")

    result = []

    for keyword in keywords:
        result.append(keyword)
        if word != "" and word not in keyword:
            result.append(keyword + " " + word)

    return list(dict.fromkeys(result))


def search_kakao_places(query, size=15):
    url = "https://dapi.kakao.com/v2/local/search/keyword.json"

    headers = {
        "Authorization": "KakaoAK " + KAKAO_REST_API_KEY.strip()
    }

    params = {
        "query": query,
        "x": "129.0896",
        "y": "35.2338",
        "radius": 2500,
        "size": size,
        "sort": "accuracy"
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=10)
    except Exception as e:
        st.error("카카오 API 요청 중 오류가 발생했습니다.")
        st.write(e)
        return []

    if response.status_code != 200:
        st.error("카카오 API 오류")
        st.write("상태코드:", response.status_code)
        st.write(response.text)
        return []

    return response.json().get("documents", [])


def search_naver_blog_items(query, display=50):
    url = "https://openapi.naver.com/v1/search/blog.json"

    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID.strip(),
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET.strip()
    }

    params = {
        "query": query,
        "display": display,
        "sort": "sim"
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=10)
    except Exception as e:
        st.error("네이버 API 요청 중 오류가 발생했습니다.")
        st.write(e)
        return []

    if response.status_code != 200:
        st.error("네이버 API 오류")
        st.write("상태코드:", response.status_code)
        st.write(response.text)
        return []

    return response.json().get("items", [])


def is_matching_food(place, food_type):
    if food_type == "상관없음":
        return True

    text = (
        place.get("place_name", "") + " " +
        place.get("category_name", "") + " " +
        place.get("address_name", "")
    )

    food_words = {
        "한식": ["한식", "국밥", "찌개", "백반", "불고기", "고기", "삼겹살", "덮밥"],
        "일식": ["일식", "라멘", "돈까스", "카츠", "초밥", "스시", "우동", "일본"],
        "중식": ["중식", "중국", "짜장", "짬뽕", "탕수육", "마라", "양꼬치", "훠궈"],
        "양식": ["양식", "파스타", "피자", "스테이크", "브런치", "버거"],
        "분식": ["분식", "떡볶이", "김밥", "라볶이", "순대", "튀김"],
        "고기": ["고기", "삼겹살", "고깃집", "갈비", "돼지", "소고기", "불고기"]
    }

    for word in food_words.get(food_type, []):
        if word in text:
            return True

    return False


def remove_duplicates(place_list):
    result = []
    names = set()

    for place in place_list:
        name = place.get("place_name", "")

        if name not in names:
            result.append(place)
            names.add(name)

    return result


def calc_blog_score(restaurant, items):
    score = 0
    matched_count = 0

    short_name = restaurant.replace("부산대본점", "")
    short_name = short_name.replace("본점", "")
    short_name = short_name.strip()

    for item in items:
        title = clean_html(item.get("title", ""))
        desc = clean_html(item.get("description", ""))

        text = title + " " + desc
        item_score = 0

        if restaurant in title:
            item_score += 4
        if restaurant in desc:
            item_score += 3
        if short_name != "" and short_name in title:
            item_score += 3
        if short_name != "" and short_name in desc:
            item_score += 2
        if "부산대" in text:
            item_score += 1
        if "맛집" in text:
            item_score += 1
        if "후기" in text:
            item_score += 1
        if "추천" in text:
            item_score += 1

        if item_score > 0:
            matched_count += 1
            score += item_score

    return matched_count, score


def make_reason(row, situation):
    reasons = []

    if row["카카오순위"] <= 3:
        reasons.append("카카오 검색 결과 상위권에 있는 음식점입니다.")
    else:
        reasons.append("부산대 주변 음식점 검색 결과에 포함된 후보입니다.")

    if row["관련블로그글수"] >= 20:
        reasons.append("네이버 블로그에서 관련 후기가 많이 확인되었습니다.")
    elif row["관련블로그글수"] >= 5:
        reasons.append("네이버 블로그에서 일정 수준 이상 언급된 음식점입니다.")
    else:
        reasons.append("블로그 언급량은 많지 않지만 카카오 검색 결과를 기준으로 추천되었습니다.")

    if situation == "혼밥":
        reasons.append("혼밥 조건을 반영하여 검색한 결과입니다.")
    elif situation == "점심":
        reasons.append("점심 식사 후보로 적합합니다.")
    elif situation == "친구와 식사":
        reasons.append("친구와 함께 가기 좋은 식사 후보입니다.")
    else:
        reasons.append("든든한 한 끼 후보로 추천되었습니다.")

    return reasons


# =========================
# 화면
# =========================

check_api_keys()

st.markdown("""
<div class="hero">
    <h1>🍽️ 부산대 점심 뭐 먹지?</h1>
    <p>카카오 장소 검색과 네이버 블로그 후기를 분석해서 부산대 근처 맛집을 추천합니다.</p>
</div>
""", unsafe_allow_html=True)

st.markdown('<div class="search-box">', unsafe_allow_html=True)

col1, col2 = st.columns(2)

with col1:
    food_type = st.selectbox(
        "먹고 싶은 음식 종류",
        ["상관없음", "한식", "일식", "중식", "양식", "분식", "고기"]
    )

with col2:
    situation = st.selectbox(
        "상황 선택",
        ["점심", "혼밥", "친구와 식사", "든든한 한 끼"]
    )

search_btn = st.button("맛집 추천받기")

st.markdown('</div>', unsafe_allow_html=True)


if search_btn:

    search_keywords = make_search_keywords(food_type, situation)

    st.markdown("### 🔎 검색 키워드")
    st.info(", ".join(search_keywords))

    all_places = []

    for keyword in search_keywords:
        places = search_kakao_places(keyword, size=15)

        for place in places:
            category = place.get("category_name", "")

            if "카페" in category:
                continue

            if "음식점" not in category:
                continue

            if is_matching_food(place, food_type):
                all_places.append(place)

        all_places = remove_duplicates(all_places)

        if len(all_places) >= 8:
            break

    if len(all_places) < 5:
        fallback_keywords = ["부산대 맛집", "부산대 밥집", "부산대 점심"]

        for keyword in fallback_keywords:
            places = search_kakao_places(keyword, size=15)

            for place in places:
                category = place.get("category_name", "")

                if "카페" in category:
                    continue

                if "음식점" not in category:
                    continue

                all_places.append(place)

            all_places = remove_duplicates(all_places)

            if len(all_places) >= 5:
                break

    restaurant_list = []

    for rank, place in enumerate(all_places, start=1):
        restaurant_list.append({
            "식당명": place.get("place_name", ""),
            "카테고리": place.get("category_name", ""),
            "주소": place.get("address_name", ""),
            "전화번호": place.get("phone", ""),
            "카카오순위": rank,
            "카카오URL": place.get("place_url", "")
        })

    df = pd.DataFrame(restaurant_list)

    if len(df) == 0:
        st.warning("검색 결과가 없습니다. 음식 종류를 다르게 선택해보세요.")
        st.stop()

    result_list = []

    with st.spinner("네이버 블로그 데이터를 분석하는 중입니다..."):
        for _, row in df.iterrows():

            restaurant = row["식당명"]
            naver_query = "부산대 " + restaurant + " 후기"

            blog_items = search_naver_blog_items(naver_query, display=50)

            matched_count, blog_score = calc_blog_score(restaurant, blog_items)

            kakao_score = max(1, 16 - int(row["카카오순위"])) * 10
            food_index = kakao_score + blog_score

            result_list.append({
                "식당명": restaurant,
                "카테고리": row["카테고리"],
                "주소": row["주소"],
                "전화번호": row["전화번호"],
                "카카오순위": row["카카오순위"],
                "관련블로그글수": matched_count,
                "블로그점수": blog_score,
                "카카오점수": kakao_score,
                "맛집지수": food_index,
                "카카오URL": row["카카오URL"]
            })

            time.sleep(0.15)

    result_df = pd.DataFrame(result_list)
    result_df = result_df.sort_values(by="맛집지수", ascending=False)

    st.markdown("## 🏆 추천 맛집 TOP 3")

    top3 = result_df.head(3)

    for i, (_, row) in enumerate(top3.iterrows(), start=1):
        reasons = make_reason(row, situation)

        st.markdown(f"""
        <div class="card">
            <div class="rank-badge">{i}위</div>
            <div class="food-title">{row['식당명']}</div>
            <div class="info-line">📌 {row['카테고리']}</div>
            <div class="info-line">📍 {row['주소']}</div>
            <div class="info-line">☎️ {row['전화번호'] if row['전화번호'] != '' else '정보 없음'}</div>
            <div class="score-box">맛집지수 {int(row['맛집지수'])}점</div>
            <div class="reason-box">
                ✅ {reasons[0]}<br>
                ✅ {reasons[1]}<br>
                ✅ {reasons[2]}
            </div>
            <br>
            <a href="{row['카카오URL']}" target="_blank">🗺️ 카카오맵에서 보기</a>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("## 🎲 오늘 뭐 먹지? 랜덤 추천")

    if len(result_df) >= 5:
        random_pick = result_df.head(5).sample(1).iloc[0]
    else:
        random_pick = result_df.sample(1).iloc[0]

    st.markdown(f"""
    <div class="random-box">
        오늘은 {random_pick['식당명']} 어떠세요?
    </div>
    """, unsafe_allow_html=True)

    st.markdown("## 📊 전체 분석 결과")

    st.dataframe(
        result_df[
            [
                "식당명",
                "카테고리",
                "카카오순위",
                "관련블로그글수",
                "블로그점수",
                "카카오점수",
                "맛집지수"
            ]
        ],
        use_container_width=True
    )

    st.markdown("## 📈 부산대 맛집지수 그래프")

    fig, ax = plt.subplots(figsize=(12, 6))

    ax.bar(result_df["식당명"], result_df["맛집지수"])

    ax.set_title("부산대 맛집별 맛집지수")
    ax.set_xlabel("식당명")
    ax.set_ylabel("맛집지수")
    ax.tick_params(axis="x", rotation=45)

    plt.tight_layout()

    st.pyplot(fig)

    st.caption("맛집지수 = 카카오 검색 순위 점수 + 네이버 블로그 관련 글 점수")
