from fastapi.testclient import TestClient
from app import app, Participant, analyze_participants, draw_verifiable_winners


def test_bot_detection_and_filtering():
    parts = [
        Participant(handle="real_alice", account_age_days=400, followers=300, following=150, comment_text="Great thread!", timestamp_sec=100),
        Participant(handle="bot_123456", account_age_days=2, followers=0, following=1200, comment_text="LFG sir!", timestamp_sec=200),
        Participant(handle="bot_123457", account_age_days=2, followers=1, following=1100, comment_text="LFG sir!", timestamp_sec=201),
        Participant(handle="bot_123458", account_age_days=3, followers=1, following=1000, comment_text="LFG sir!", timestamp_sec=202),
    ]
    res = analyze_participants(parts, risk_threshold=50)
    assert res["total_entries"] == 4
    assert res["eligible_count"] == 1
    assert res["bot_filtered_count"] == 3
    assert res["eligible"][0]["handle"] == "real_alice"


def test_verifiable_seed_determinism():
    eligible = [
        {"handle": "u1", "platform": "x"},
        {"handle": "u2", "platform": "x"},
        {"handle": "u3", "platform": "reddit"},
    ]
    d1 = draw_verifiable_winners(eligible, 2, "seed-abc")
    d2 = draw_verifiable_winners(eligible, 2, "seed-abc")
    assert d1["audit_digest"] == d2["audit_digest"]
    assert [w["handle"] for w in d1["winners"]] == [w["handle"] for w in d2["winners"]]


def test_fastapi_endpoints_and_csv_upload():
    client = TestClient(app)
    r = client.get("/")
    assert r.status_code == 200
    demo = client.get("/api/demo")
    assert demo.status_code == 200
    assert demo.json()["analysis"]["bot_filtered_count"] == 6

    csv_body = "handle,platform,account_age_days,followers,following,comment_text,timestamp_sec\nreal_user,x,500,200,100,Nice post,10\nbot_999888,x,1,0,1200,Same spam,500\nbot_999889,x,1,0,1200,Same spam,501\nbot_999890,x,1,0,1200,Same spam,502\n"
    up = client.post("/api/upload-csv?winner_count=1&seed=test", files={"file": ("entries.csv", csv_body.encode("utf-8"), "text/csv")})
    assert up.status_code == 200
    assert up.json()["draw"]["winners"][0]["handle"] == "real_user"
