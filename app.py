import csv
import hashlib
import io
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Social Raffle Anti-Bot & Growth Audit Workbench", version="1.0.0")


class Participant(BaseModel):
    handle: str
    platform: str = "x"
    account_age_days: int = 365
    followers: int = 50
    following: int = 120
    comment_text: str = ""
    timestamp_sec: int = 1795800000


class AnalyzeDrawRequest(BaseModel):
    participants: list[Participant]
    winner_count: int = Field(default=3, ge=1, le=100)
    seed: str = "2026-11-28-x-giveaway-round1"
    risk_threshold: int = Field(default=50, ge=10, le=100)


def normalize_text(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def analyze_participants(participants: list[Participant], risk_threshold: int = 50) -> dict[str, Any]:
    text_counts = Counter(normalize_text(p.comment_text) for p in participants if normalize_text(p.comment_text))
    ts_buckets = Counter(p.timestamp_sec // 5 for p in participants)
    seen_handles: set[str] = set()

    evaluated: list[dict[str, Any]] = []
    eligible: list[dict[str, Any]] = []
    flagged: list[dict[str, Any]] = []

    for p in participants:
        key = f"{p.platform.lower()}:{p.handle.lower().strip()}"
        reasons: list[str] = []
        score = 0

        if key in seen_handles:
            score += 100
            reasons.append("重复账号刷单")
        seen_handles.add(key)

        if p.account_age_days < 30:
            score += 35
            reasons.append(f"新号风险(注册{p.account_age_days}天)")
        if p.followers < 5 or (p.following > 800 and p.followers < 25):
            score += 30
            reasons.append(f"异常关注比({p.followers}/{p.following})")
        norm = normalize_text(p.comment_text)
        if norm and text_counts[norm] >= 3:
            score += 35
            reasons.append(f"模板刷屏文案(重复{text_counts[norm]}次)")
        if ts_buckets[p.timestamp_sec // 5] >= 4:
            score += 25
            reasons.append("同5秒批量并发聚集")
        if re.search(r"\d{6,}$", p.handle.strip()):
            score += 15
            reasons.append("疑似批量数字后缀ID")

        is_bot = score >= risk_threshold
        item = {
            "handle": p.handle,
            "platform": p.platform,
            "account_age_days": p.account_age_days,
            "followers": p.followers,
            "following": p.following,
            "comment_text": p.comment_text,
            "risk_score": min(score, 100),
            "is_bot": is_bot,
            "reasons": reasons,
        }
        evaluated.append(item)
        if is_bot:
            flagged.append(item)
        else:
            eligible.append(item)

    return {
        "total_entries": len(participants),
        "eligible_count": len(eligible),
        "bot_filtered_count": len(flagged),
        "eligible": eligible,
        "flagged": flagged,
        "evaluated": evaluated,
    }


def draw_verifiable_winners(eligible: list[dict[str, Any]], winner_count: int, seed: str) -> dict[str, Any]:
    ranked = []
    for idx, item in enumerate(eligible):
        material = f"{seed}|{item['platform']}|{item['handle']}|{idx}"
        proof_hash = hashlib.sha256(material.encode("utf-8")).hexdigest()
        ranked.append({**item, "proof_hash": proof_hash})
    ranked.sort(key=lambda x: x["proof_hash"])
    winners = ranked[: min(winner_count, len(ranked))]
    audit_digest = hashlib.sha256(
        json.dumps([w["proof_hash"] for w in winners], ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return {
        "seed": seed,
        "audit_digest": audit_digest,
        "winners": winners,
    }


def generate_demo_participants() -> list[Participant]:
    base_ts = 1795800000
    real_users = [
        Participant(handle="alice_builder", platform="x", account_age_days=840, followers=1240, following=310, comment_text="Love this workflow! Excited to try it out.", timestamp_sec=base_ts + 12),
        Participant(handle="dev_marcus", platform="x", account_age_days=520, followers=420, following=180, comment_text="Count me in for the giveaway!", timestamp_sec=base_ts + 85),
        Participant(handle="kaito_sol", platform="reddit", account_age_days=1120, followers=890, following=95, comment_text="Sharing with my community, looks super useful.", timestamp_sec=base_ts + 210),
        Participant(handle="nina_ops", platform="x", account_age_days=390, followers=265, following=240, comment_text="Retweeted & followed, fingers crossed!", timestamp_sec=base_ts + 430),
        Participant(handle="chen_indie", platform="x", account_age_days=610, followers=530, following=210, comment_text="Would be awesome for our growth team.", timestamp_sec=base_ts + 690),
    ]
    bots = [
        Participant(handle=f"airdrop_bot_{100000 + i}", platform="x", account_age_days=4, followers=1, following=1500, comment_text="Great project sir! LFG to the moon!", timestamp_sec=base_ts + 1000 + (i % 2))
        for i in range(6)
    ]
    return real_users + bots


def parse_csv_bytes(raw: bytes) -> list[Participant]:
    text = raw.decode("utf-8-sig", errors="ignore")
    reader = csv.DictReader(io.StringIO(text))
    items: list[Participant] = []
    for row in reader:
        items.append(
            Participant(
                handle=str(row.get("handle") or row.get("username") or "").strip(),
                platform=str(row.get("platform") or "x").strip(),
                account_age_days=int(row.get("account_age_days") or 180),
                followers=int(row.get("followers") or 0),
                following=int(row.get("following") or 0),
                comment_text=str(row.get("comment_text") or row.get("text") or ""),
                timestamp_sec=int(row.get("timestamp_sec") or 1795800000),
            )
        )
    return [p for p in items if p.handle]


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/demo")
def api_demo() -> dict[str, Any]:
    parts = generate_demo_participants()
    analysis = analyze_participants(parts)
    draw = draw_verifiable_winners(analysis["eligible"], winner_count=2, seed="2026-11-28-x-giveaway-round1")
    return {"participants": [p.model_dump() for p in parts], "analysis": analysis, "draw": draw}


@app.post("/api/analyze-draw")
def api_analyze_draw(req: AnalyzeDrawRequest) -> dict[str, Any]:
    analysis = analyze_participants(req.participants, risk_threshold=req.risk_threshold)
    draw = draw_verifiable_winners(analysis["eligible"], winner_count=req.winner_count, seed=req.seed)
    return {"analysis": analysis, "draw": draw}


@app.post("/api/upload-csv")
async def api_upload_csv(
    file: UploadFile = File(...),
    winner_count: int = 3,
    seed: str = "",
) -> dict[str, Any]:
    raw = await file.read()
    parts = parse_csv_bytes(raw)
    use_seed = seed or datetime.now().strftime("%Y%m%d-%H%M%S")
    analysis = analyze_participants(parts)
    draw = draw_verifiable_winners(analysis["eligible"], winner_count=winner_count, seed=use_seed)
    return {"analysis": analysis, "draw": draw}
