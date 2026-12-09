from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from transformers import AutoConfig, AutoModelForSeq2SeqLM, AutoTokenizer, GenerationConfig, pipeline

from .mcp_x import (
    StdioMcpClient,
    call_tool_with_candidates,
    extract_payloads,
    resolve_tool_name,
    walk_dicts,
)

try:
    import torch
except Exception:  # pragma: no cover - optional at static analysis time
    torch = None

try:
    from requests_oauthlib import OAuth1Session
except Exception:  # pragma: no cover - optional at static analysis time
    OAuth1Session = None

DEFAULT_MCP_SERVER_COMMAND = "x-twitter-mcp-server"
DEFAULT_HF_MODEL_ID = "Qwen/Qwen3.5-2B"
DEFAULT_HF_TASK = "text-generation"

TASK_ALIASES = {
    "text2text-generation": "text-generation",
}


@dataclass(frozen=True)
class IntentPlan:
    intent: str
    limit: int
    post_text: str


def _load_env_file(path: str = ".env") -> None:
    """Load key/value pairs from dotenv-style file into environment."""
    env_path = Path(path)
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"").strip("'")
        if key:
            os.environ.setdefault(key, value)


def _env_value(*names: str, default: str = "") -> str:
    """Return first non-empty environment value from candidate names."""
    for name in names:
        value = os.getenv(name)
        if value is None:
            continue
        cleaned = value.strip()
        if cleaned:
            return cleaned
    return default


def _env_bool(*names: str, default: bool) -> bool:
    """Read a boolean flag from env names with common truthy/falsey values."""
    raw = _env_value(*names, default="")
    if not raw:
        return default
    lowered = raw.lower()
    if lowered in {"1", "true", "yes", "y", "on"}:
        return True
    if lowered in {"0", "false", "no", "n", "off"}:
        return False
    return default


def parse_args() -> argparse.Namespace:
    """Parse CLI options for MCP transport, routing, and X operations."""
    _load_env_file(".env")

    parser = argparse.ArgumentParser(description="Chat with local X assistant using MCP + optional local Qwen router")
    parser.add_argument(
        "--mcp-server-command",
        default=_env_value("MCP_SERVER_COMMAND", default=DEFAULT_MCP_SERVER_COMMAND),
        help='Command used to launch MCP server, e.g. "x-twitter-mcp-server"',
    )
    parser.add_argument(
        "--mcp-startup-timeout",
        type=int,
        default=int(_env_value("MCP_STARTUP_TIMEOUT", default="20")),
        help="Seconds to wait for MCP startup and initialize",
    )
    parser.add_argument(
        "--mcp-request-timeout",
        type=int,
        default=int(_env_value("MCP_REQUEST_TIMEOUT", default="45")),
        help="Seconds to wait for each MCP request",
    )
    parser.add_argument(
        "--max-posts",
        type=int,
        default=int(_env_value("X_MAX_POSTS", default="5")),
        help="Default number of posts to read",
    )
    parser.add_argument(
        "--max-dms",
        type=int,
        default=int(_env_value("X_MAX_DMS", default="10")),
        help="Default number of direct messages to read",
    )
    parser.add_argument(
        "--max-likes-per-post",
        type=int,
        default=int(_env_value("X_MAX_LIKES_PER_POST", default="20")),
        help="Maximum liking users to request per post",
    )

    parser.add_argument(
        "--hf-model-id",
        default=_env_value("LOCAL_HF_MODEL_ID", default=DEFAULT_HF_MODEL_ID),
        help="Local model used to route natural-language commands",
    )
    parser.add_argument(
        "--hf-task",
        default=_env_value("LOCAL_HF_TASK", default=DEFAULT_HF_TASK),
        help="Transformers task for the local model",
    )
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=int(_env_value("LOCAL_MAX_NEW_TOKENS", default="220")),
        help="Max new tokens used in LLM routing prompt",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=float(_env_value("LOCAL_TEMPERATURE", default="0.0")),
        help="Temperature for local LLM routing",
    )
    parser.add_argument(
        "--disable-llm-router",
        action="store_true",
        help="Disable local model router and use keyword-only routing",
    )

    parser.add_argument(
        "--enable-dm-rest-fallback",
        action="store_true",
        default=_env_bool("X_ENABLE_DM_REST_FALLBACK", default=True),
        help="Enable REST fallback for DMs via X API v1.1 when MCP tool is unavailable",
    )
    parser.add_argument("--json-output", action="store_true")
    return parser.parse_args()


def _normalize_task(task: str) -> str:
    requested = (task or "").strip().lower()
    if not requested:
        return "text-generation"
    return TASK_ALIASES.get(requested, requested)


def _safe_model_max_input_tokens(tokenizer: Any, default_max_tokens: int = 2048) -> int:
    model_max = getattr(tokenizer, "model_max_length", None)
    if not isinstance(model_max, int) or model_max <= 0 or model_max > 100_000:
        return default_max_tokens
    return model_max


def _build_generator(task: str, model_id: str):
    """Create local generation backend for seq2seq or causal model families."""
    if torch is None:
        raise RuntimeError("PyTorch is required for local generation. Install torch in your environment.")

    pipeline_device = -1
    model_device = "cpu"
    if torch.cuda.is_available():
        pipeline_device = 0
        model_device = "cuda"

    normalized_task = _normalize_task(task)
    try:
        config = AutoConfig.from_pretrained(model_id)
    except Exception:
        config = None

    if config is not None and bool(getattr(config, "is_encoder_decoder", False)):
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_id)
        model.to(model_device)
        model.eval()
        return {
            "engine": "seq2seq-manual",
            "model": model,
            "tokenizer": tokenizer,
            "device": model_device,
        }

    try:
        pipe = pipeline(
            normalized_task,
            model=model_id,
            tokenizer=model_id,
            device=pipeline_device,
        )
        model_obj = getattr(pipe, "model", None)
        generation_config = getattr(model_obj, "generation_config", None)
        if generation_config is not None:
            if hasattr(generation_config, "do_sample"):
                generation_config.do_sample = False
            if hasattr(generation_config, "temperature"):
                generation_config.temperature = 1.0
            if hasattr(generation_config, "top_p"):
                generation_config.top_p = 1.0
            if hasattr(generation_config, "top_k"):
                generation_config.top_k = 50
            if hasattr(generation_config, "max_length"):
                generation_config.max_length = None
        return pipe
    except Exception as exc:
        raise RuntimeError(
            f"Could not build local generator for task '{task}' and model '{model_id}'."
        ) from exc


def _generate_text(generator: Any, prompt: str, max_new_tokens: int, temperature: float) -> str:
    """Generate text using manual seq2seq path or transformers pipeline."""
    if isinstance(generator, dict) and str(generator.get("engine", "")).endswith("-manual"):
        if torch is None:
            raise RuntimeError("PyTorch is required for manual generation.")
        model = generator.get("model")
        tokenizer = generator.get("tokenizer")
        device = str(generator.get("device", "cpu"))
        if model is None or tokenizer is None:
            raise RuntimeError("Manual generator is missing model/tokenizer.")

        max_input_tokens = _safe_model_max_input_tokens(tokenizer)
        inputs = tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=max_input_tokens,
        )
        if device == "cuda":
            inputs = {key: value.to("cuda") for key, value in inputs.items()}

        generation_kwargs: dict[str, Any] = {
            "max_new_tokens": max_new_tokens,
            "do_sample": temperature > 0,
        }
        if temperature > 0:
            generation_kwargs["temperature"] = temperature

        with torch.no_grad():
            output_ids = model.generate(**inputs, **generation_kwargs)

        text = tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()
        return text

    generation_kwargs: dict[str, Any] = {}
    model_obj = getattr(generator, "model", None)
    base_cfg = getattr(model_obj, "generation_config", None)
    if base_cfg is not None:
        cfg = GenerationConfig.from_dict(base_cfg.to_dict())
        cfg.max_new_tokens = max_new_tokens
        cfg.max_length = None
        cfg.do_sample = temperature > 0
        if temperature > 0:
            cfg.temperature = temperature
        else:
            cfg.temperature = 1.0
            cfg.top_p = 1.0
            cfg.top_k = 50
        generation_kwargs["generation_config"] = cfg
    else:
        generation_kwargs["max_new_tokens"] = max_new_tokens
        generation_kwargs["do_sample"] = temperature > 0
        if temperature > 0:
            generation_kwargs["temperature"] = temperature

    result = generator(prompt, **generation_kwargs)

    if isinstance(result, list) and result:
        candidate = result[0]
        if isinstance(candidate, dict):
            for key in ("generated_text", "summary_text", "text"):
                if key in candidate:
                    generated = str(candidate[key]).strip()
                    if generated.startswith(prompt):
                        generated = generated[len(prompt) :].strip()
                    return generated
        generated = str(candidate).strip()
        if generated.startswith(prompt):
            generated = generated[len(prompt) :].strip()
        return generated

    generated = str(result).strip()
    if generated.startswith(prompt):
        generated = generated[len(prompt) :].strip()
    return generated


def _extract_json_object(text: str) -> str | None:
    raw = (text or "").strip()
    if not raw:
        return None

    start = raw.find("{")
    if start < 0:
        return None

    depth = 0
    in_string = False
    escaped = False

    for idx in range(start, len(raw)):
        ch = raw[idx]

        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue

        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return raw[start : idx + 1]

    return None


def _parse_router_output(raw: str, default_limit: int) -> IntentPlan | None:
    blob = _extract_json_object(raw)
    if blob is None:
        return None

    try:
        parsed = json.loads(blob)
    except json.JSONDecodeError:
        return None

    if not isinstance(parsed, dict):
        return None

    intent = str(parsed.get("intent", "")).strip().lower()
    if intent not in {"recent_posts", "recent_received_likes", "recent_dms", "create_post", "help"}:
        return None

    limit_raw = parsed.get("limit", default_limit)
    try:
        limit = int(limit_raw)
    except Exception:
        limit = default_limit
    limit = max(1, min(50, limit))

    post_text = str(parsed.get("post_text", "")).strip()
    return IntentPlan(intent=intent, limit=limit, post_text=post_text)


def _keyword_router(message: str, default_limit: int) -> IntentPlan:
    text = (message or "").strip()
    lowered = text.lower()

    if lowered in {"help", "ayuda", "?"}:
        return IntentPlan(intent="help", limit=default_limit, post_text="")

    if lowered.startswith("/post "):
        return IntentPlan(intent="create_post", limit=default_limit, post_text=text[6:].strip())

    if lowered.startswith("post "):
        return IntentPlan(intent="create_post", limit=default_limit, post_text=text[5:].strip())

    if re.search(r"\b(dm|dms|mensaje|mensajes|direct message|directo|directos)\b", lowered):
        return IntentPlan(intent="recent_dms", limit=default_limit, post_text="")

    if re.search(r"\b(likes|like|me gusta|corazones|favoritos)\b", lowered):
        return IntentPlan(intent="recent_received_likes", limit=default_limit, post_text="")

    if re.search(r"\b(publica|postea|tweeta|twittea|escribe|publicar|postear|tweet)\b", lowered):
        quoted = re.findall(r'"([^"]+)"', text)
        if quoted:
            return IntentPlan(intent="create_post", limit=default_limit, post_text=quoted[0].strip())

    if re.search(r"\b(post|posts|tweet|tweets|timeline|publicaciones)\b", lowered):
        return IntentPlan(intent="recent_posts", limit=default_limit, post_text="")

    return IntentPlan(intent="help", limit=default_limit, post_text="")


def _route_intent(message: str, default_limit: int, generator: Any | None, args: argparse.Namespace) -> IntentPlan:
    keyword_plan = _keyword_router(message, default_limit=default_limit)
    if args.disable_llm_router or generator is None:
        return keyword_plan

    prompt = "\n".join(
        [
            "You are a strict JSON router for X/Twitter assistant actions.",
            "Return one JSON object and nothing else.",
            "Schema:",
            '{"intent":"recent_posts|recent_received_likes|recent_dms|create_post|help","limit":5,"post_text":""}',
            "Rules:",
            "- Use create_post only when the user asks to publish/write/send a tweet/post.",
            "- Use recent_dms for direct messages inbox queries.",
            "- Use recent_received_likes for likes received on own posts.",
            "- Use recent_posts for reading own recent posts.",
            "- Keep limit in [1, 50].",
            "- If user intent is unclear, choose help.",
            f"User message: {message}",
            "JSON:",
        ]
    )

    try:
        raw = _generate_text(
            generator,
            prompt=prompt,
            max_new_tokens=max(60, min(240, args.max_new_tokens)),
            temperature=args.temperature,
        )
        parsed = _parse_router_output(raw, default_limit=default_limit)
        if parsed is not None:
            if parsed.intent == "create_post" and not parsed.post_text:
                return keyword_plan
            return parsed
    except Exception:
        return keyword_plan

    return keyword_plan


def _tool_args_with_account(base: dict[str, Any], account: str) -> dict[str, Any]:
    account_value = (account or "").strip()
    merged = dict(base)
    if account_value:
        merged["account"] = account_value
    return merged


def _resolve_identity_from_records(records: list[dict[str, Any]]) -> dict[str, str]:
    user_id = ""
    username = ""

    for record in records:
        for key in ("user_id", "id", "id_str", "rest_id"):
            value = str(record.get(key, "")).strip()
            if value and len(value) >= 3 and value.lower() != "true":
                user_id = user_id or value
                break

        for key in ("username", "screen_name", "handle", "user_name"):
            value = str(record.get(key, "")).strip().lstrip("@")
            if value:
                username = username or value
                break

    return {"user_id": user_id, "username": username}


def _records_from_tool_result(result: dict[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for payload in extract_payloads(result):
        records.extend(walk_dicts(payload))
    return records


def _parse_datetime(value: str) -> datetime:
    text = (value or "").strip()
    if not text:
        return datetime.min.replace(tzinfo=timezone.utc)

    if text.isdigit():
        try:
            ts = int(text)
            if ts > 1_000_000_000_000:
                return datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc)
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except Exception:
            return datetime.min.replace(tzinfo=timezone.utc)

    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except Exception:
        return datetime.min.replace(tzinfo=timezone.utc)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _extract_posts(result: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    for record in _records_from_tool_result(result):
        post_id = ""
        for key in ("id", "id_str", "tweet_id", "post_id", "rest_id"):
            value = str(record.get(key, "")).strip()
            if value and value.lower() != "none":
                post_id = value
                break

        text = ""
        for key in ("full_text", "text", "tweet_text", "content"):
            value = str(record.get(key, "")).strip()
            if value and len(value) > 2:
                text = value
                break

        if not post_id or not text:
            continue
        if post_id in seen:
            continue

        created_at = ""
        for key in ("created_at", "createdAt", "timestamp", "time"):
            value = str(record.get(key, "")).strip()
            if value:
                created_at = value
                break

        like_count = None
        metrics = record.get("public_metrics")
        if isinstance(metrics, dict):
            raw_like = metrics.get("like_count")
            try:
                like_count = int(raw_like)
            except Exception:
                like_count = None

        if like_count is None:
            for key in ("favorite_count", "like_count", "likes"):
                raw_like = record.get(key)
                try:
                    like_count = int(raw_like)
                    break
                except Exception:
                    continue

        seen.add(post_id)
        out.append(
            {
                "post_id": post_id,
                "text": text,
                "created_at": created_at,
                "like_count": like_count,
            }
        )

    out.sort(key=lambda row: _parse_datetime(str(row.get("created_at", ""))), reverse=True)
    return out[: max(1, limit)]


def _extract_users(result: dict[str, Any], limit: int) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    for record in _records_from_tool_result(result):
        user_id = ""
        for key in ("id", "user_id", "id_str", "rest_id"):
            value = str(record.get(key, "")).strip()
            if value and value.lower() != "none":
                user_id = value
                break

        username = ""
        for key in ("username", "screen_name", "handle", "user_name"):
            value = str(record.get(key, "")).strip().lstrip("@")
            if value:
                username = value
                break

        name = str(record.get("name", "")).strip()

        if not user_id and not username:
            continue

        key = user_id or username.lower()
        if key in seen:
            continue
        seen.add(key)

        out.append({"user_id": user_id, "username": username, "name": name})

    return out[: max(1, limit)]


def _extract_dms_from_result(result: dict[str, Any], limit: int) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []

    for payload in extract_payloads(result):
        events: list[Any] = []
        if isinstance(payload, dict) and isinstance(payload.get("events"), list):
            events = payload.get("events") or []
        elif isinstance(payload, list):
            events = payload

        for event in events:
            if not isinstance(event, dict):
                continue
            message_create = event.get("message_create")
            text = ""
            sender_id = ""
            recipient_id = ""

            if isinstance(message_create, dict):
                message_data = message_create.get("message_data")
                if isinstance(message_data, dict):
                    text = str(message_data.get("text", "")).strip()
                sender_id = str(message_create.get("sender_id", "")).strip()
                target = message_create.get("target")
                if isinstance(target, dict):
                    recipient_id = str(target.get("recipient_id", "")).strip()

            if not text:
                text = str(event.get("text", "")).strip()
            created = str(event.get("created_timestamp", "")).strip() or str(event.get("created_at", "")).strip()

            if text:
                out.append(
                    {
                        "message_id": str(event.get("id", "")).strip(),
                        "text": text,
                        "sender_id": sender_id,
                        "recipient_id": recipient_id,
                        "created_at": created,
                    }
                )

    out.sort(key=lambda row: _parse_datetime(str(row.get("created_at", ""))), reverse=True)
    return out[: max(1, limit)]


def _shorten(text: str, max_chars: int = 120) -> str:
    cleaned = " ".join((text or "").split())
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[:max_chars].rstrip() + "..."


def _call_tool(
    client: StdioMcpClient,
    available_tools: list[str],
    aliases: list[str],
    arg_candidates: list[dict[str, Any]],
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    resolved = resolve_tool_name(available_tools, aliases)
    if resolved is None:
        raise RuntimeError(f"No compatible MCP tool found. Aliases tried: {', '.join(aliases)}")

    result, used_args = call_tool_with_candidates(client, resolved, arg_candidates)
    return resolved, used_args, result


def _resolve_identity(
    client: StdioMcpClient,
    available_tools: list[str],
    mcp_account: str,
) -> dict[str, str]:
    user_id = _env_value("X_USER_ID", "TWITTER_USER_ID", default="")
    username = _env_value("X_USERNAME", "TWITTER_USERNAME", default="").lstrip("@")

    if user_id and username:
        return {"user_id": user_id, "username": username}

    identity_aliases = [
        "get_authenticated_user",
        "getAuthenticatedUser",
        "get_me",
        "whoami",
        "verify_auth",
        "get_user_profile",
    ]

    resolved = resolve_tool_name(available_tools, identity_aliases)
    if resolved is None:
        return {"user_id": user_id, "username": username}

    arg_candidates = [_tool_args_with_account({}, mcp_account)]

    try:
        result, _ = call_tool_with_candidates(client, resolved, arg_candidates)
    except Exception:
        return {"user_id": user_id, "username": username}

    resolved_identity = _resolve_identity_from_records(_records_from_tool_result(result))
    return {
        "user_id": user_id or resolved_identity.get("user_id", ""),
        "username": username or resolved_identity.get("username", ""),
    }


def _fetch_recent_posts(
    client: StdioMcpClient,
    available_tools: list[str],
    mcp_account: str,
    limit: int,
) -> dict[str, Any]:
    identity = _resolve_identity(client, available_tools, mcp_account)
    user_id = identity.get("user_id", "")
    username = identity.get("username", "")

    attempts: list[tuple[list[str], list[dict[str, Any]], str]] = []

    if username:
        attempts.append(
            (
                ["search_twitter", "searchTwitter", "search_posts", "search_tweets"],
                [
                    _tool_args_with_account({"query": f"from:{username}", "limit": limit}, mcp_account),
                    _tool_args_with_account({"query": f"from:{username}", "max_results": limit}, mcp_account),
                    _tool_args_with_account({"q": f"from:{username}", "limit": limit}, mcp_account),
                ],
                "search_by_username",
            )
        )

    attempts.append(
        (
            ["getUserTimeline", "get_user_timeline", "get_user_tweets", "get_my_tweets", "get_timeline"],
            [
                _tool_args_with_account({"user_id": user_id, "max_results": limit}, mcp_account),
                _tool_args_with_account({"userId": user_id, "max_results": limit}, mcp_account),
                _tool_args_with_account({"id": user_id, "limit": limit}, mcp_account),
                _tool_args_with_account({"limit": limit}, mcp_account),
                _tool_args_with_account({}, mcp_account),
            ],
            "timeline",
        )
    )

    last_error = ""
    for aliases, arg_candidates, mode in attempts:
        resolved = resolve_tool_name(available_tools, aliases)
        if resolved is None:
            continue
        try:
            result, used_args = call_tool_with_candidates(client, resolved, arg_candidates)
            posts = _extract_posts(result, limit=limit)
            if posts:
                return {
                    "status": "ok",
                    "mode": mode,
                    "identity": identity,
                    "mcp_tool": resolved,
                    "used_args": used_args,
                    "posts": posts,
                }
        except Exception as exc:
            last_error = str(exc)

    if not last_error:
        last_error = "No compatible MCP timeline/search tool available."

    return {
        "status": "error",
        "identity": identity,
        "posts": [],
        "error": last_error,
    }


def _fetch_recent_received_likes(
    client: StdioMcpClient,
    available_tools: list[str],
    mcp_account: str,
    posts_limit: int,
    likes_per_post: int,
) -> dict[str, Any]:
    posts_response = _fetch_recent_posts(
        client=client,
        available_tools=available_tools,
        mcp_account=mcp_account,
        limit=posts_limit,
    )
    posts = posts_response.get("posts", []) if isinstance(posts_response.get("posts"), list) else []
    if not posts:
        return {
            "status": "error",
            "error": posts_response.get("error", "Could not load recent posts."),
            "posts": [],
        }

    likers_aliases = ["getLikingUsers", "get_liking_users", "get_tweet_liking_users", "get_liking_users_by_tweet"]
    details_aliases = ["getSinglePost", "get_single_post", "get_tweet_details", "get_post", "get_tweet"]

    likers_tool = resolve_tool_name(available_tools, likers_aliases)
    details_tool = resolve_tool_name(available_tools, details_aliases)

    results: list[dict[str, Any]] = []

    for post in posts:
        post_id = str(post.get("post_id", "")).strip()
        if not post_id:
            continue

        row: dict[str, Any] = {
            "post_id": post_id,
            "text": str(post.get("text", "")).strip(),
            "created_at": str(post.get("created_at", "")).strip(),
            "like_count": post.get("like_count"),
            "liking_users": [],
        }

        if likers_tool:
            arg_candidates = [
                _tool_args_with_account({"id": post_id, "max_results": likes_per_post}, mcp_account),
                _tool_args_with_account({"tweet_id": post_id, "max_results": likes_per_post}, mcp_account),
                _tool_args_with_account({"post_id": post_id, "limit": likes_per_post}, mcp_account),
                _tool_args_with_account({"id": post_id, "limit": likes_per_post}, mcp_account),
            ]
            try:
                result, _ = call_tool_with_candidates(client, likers_tool, arg_candidates)
                users = _extract_users(result, limit=likes_per_post)
                row["liking_users"] = users
            except Exception as exc:
                row["likers_error"] = str(exc)

        if (row.get("like_count") is None) and details_tool:
            arg_candidates = [
                _tool_args_with_account({"id": post_id}, mcp_account),
                _tool_args_with_account({"tweet_id": post_id}, mcp_account),
                _tool_args_with_account({"post_id": post_id}, mcp_account),
            ]
            try:
                detail_result, _ = call_tool_with_candidates(client, details_tool, arg_candidates)
                detail_posts = _extract_posts(detail_result, limit=1)
                if detail_posts:
                    row["like_count"] = detail_posts[0].get("like_count")
            except Exception:
                pass

        results.append(row)

    mode = "liking_users"
    if likers_tool is None:
        mode = "counts_only"

    return {
        "status": "ok",
        "mode": mode,
        "posts": results,
        "mcp_likers_tool": likers_tool or "",
        "mcp_details_tool": details_tool or "",
    }


def _fetch_dms_via_rest(limit: int) -> dict[str, Any]:
    if OAuth1Session is None:
        return {
            "status": "error",
            "error": "requests-oauthlib is not installed. Install dependencies with: pip install -r requirements.txt",
            "messages": [],
        }

    consumer_key = _env_value("TWITTER_API_KEY", "X_API_KEY", default="")
    consumer_secret = _env_value("TWITTER_API_SECRET", "X_API_SECRET", default="")
    access_token = _env_value("TWITTER_ACCESS_TOKEN", "X_ACCESS_TOKEN", default="")
    access_secret = _env_value("TWITTER_ACCESS_TOKEN_SECRET", "X_ACCESS_TOKEN_SECRET", default="")

    if not all([consumer_key, consumer_secret, access_token, access_secret]):
        return {
            "status": "error",
            "error": (
                "DM REST fallback requires OAuth1 credentials: "
                "TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET."
            ),
            "messages": [],
        }

    base_url = _env_value("X_API_BASE_URL", default="https://api.x.com").rstrip("/")
    endpoint = f"{base_url}/1.1/direct_messages/events/list.json"

    session = OAuth1Session(
        client_key=consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=access_token,
        resource_owner_secret=access_secret,
    )

    try:
        response = session.get(endpoint, params={"count": max(1, min(50, limit))}, timeout=30)
    except Exception as exc:
        return {"status": "error", "error": f"DM REST call failed: {exc}", "messages": []}

    if response.status_code < 200 or response.status_code >= 300:
        preview = response.text[:400].strip()
        return {
            "status": "error",
            "error": f"DM REST call returned HTTP {response.status_code}: {preview}",
            "messages": [],
        }

    try:
        payload = response.json()
    except Exception as exc:
        return {"status": "error", "error": f"Invalid DM REST JSON response: {exc}", "messages": []}

    result = {"structuredContent": payload}
    messages = _extract_dms_from_result(result, limit=limit)
    return {
        "status": "ok",
        "mode": "rest_v1_1",
        "messages": messages,
        "endpoint": endpoint,
    }


def _fetch_recent_dms(
    client: StdioMcpClient,
    available_tools: list[str],
    mcp_account: str,
    limit: int,
    enable_rest_fallback: bool,
) -> dict[str, Any]:
    dm_aliases = [
        "get_recent_dms",
        "get_direct_messages",
        "list_direct_messages",
        "get_dms",
        "get_messages",
        "get_direct_message_events",
    ]

    dm_tool = resolve_tool_name(available_tools, dm_aliases)
    if dm_tool is not None:
        arg_candidates = [
            _tool_args_with_account({"limit": limit}, mcp_account),
            _tool_args_with_account({"count": limit}, mcp_account),
            _tool_args_with_account({}, mcp_account),
        ]
        try:
            result, used_args = call_tool_with_candidates(client, dm_tool, arg_candidates)
            messages = _extract_dms_from_result(result, limit=limit)
            if messages:
                return {
                    "status": "ok",
                    "mode": "mcp",
                    "mcp_tool": dm_tool,
                    "used_args": used_args,
                    "messages": messages,
                }
        except Exception as exc:
            mcp_error = str(exc)
            if not enable_rest_fallback:
                return {
                    "status": "error",
                    "error": f"MCP DM tool failed: {mcp_error}",
                    "messages": [],
                }

    if not enable_rest_fallback:
        return {
            "status": "error",
            "error": "No DM MCP tool available and REST fallback disabled.",
            "messages": [],
        }

    return _fetch_dms_via_rest(limit=limit)


def _create_post(
    client: StdioMcpClient,
    available_tools: list[str],
    mcp_account: str,
    text: str,
) -> dict[str, Any]:
    post_text = (text or "").strip()
    if not post_text:
        return {"status": "error", "error": "Post text is empty."}

    aliases = ["createPost", "post_tweet", "create_tweet", "create_post", "tweet"]
    resolved = resolve_tool_name(available_tools, aliases)
    if resolved is None:
        return {
            "status": "error",
            "error": "No compatible MCP create-post tool found.",
        }

    arg_candidates = [
        _tool_args_with_account({"text": post_text}, mcp_account),
        _tool_args_with_account({"status": post_text}, mcp_account),
        _tool_args_with_account({"tweet_text": post_text}, mcp_account),
        _tool_args_with_account({"content": post_text}, mcp_account),
    ]

    try:
        result, used_args = call_tool_with_candidates(client, resolved, arg_candidates)
    except Exception as exc:
        return {"status": "error", "error": f"Could not create post: {exc}"}

    posts = _extract_posts(result, limit=1)
    created = posts[0] if posts else {"text": post_text}

    return {
        "status": "ok",
        "mcp_tool": resolved,
        "used_args": used_args,
        "created_post": created,
    }


def _print_help() -> None:
    print("Comandos sugeridos:")
    print("- \"dame mis ultimos posts\"")
    print("- \"quiero ver los ultimos likes recibidos\"")
    print("- \"muestra mis ultimos mensajes directos\"")
    print("- \"publica: Tu texto aqui\" o /post Tu texto aqui")


def _print_posts(result: dict[str, Any]) -> None:
    posts = result.get("posts", [])
    if not isinstance(posts, list) or not posts:
        print("No se encontraron posts.")
        error = str(result.get("error", "")).strip()
        if error:
            print(f"Detalle: {error}")
        return

    print(f"Posts encontrados: {len(posts)}")
    for idx, row in enumerate(posts, start=1):
        if not isinstance(row, dict):
            continue
        post_id = str(row.get("post_id", "")).strip()
        created_at = str(row.get("created_at", "")).strip() or "(sin fecha)"
        like_count = row.get("like_count")
        likes_text = f"likes={like_count}" if like_count is not None else "likes=?"
        print(f"- [{idx}] {created_at} | {likes_text} | id={post_id}")
        print(f"  {_shorten(str(row.get('text', '')), max_chars=180)}")


def _print_likes(result: dict[str, Any]) -> None:
    posts = result.get("posts", [])
    if not isinstance(posts, list) or not posts:
        print("No se pudo obtener likes recibidos.")
        error = str(result.get("error", "")).strip()
        if error:
            print(f"Detalle: {error}")
        return

    mode = str(result.get("mode", "")).strip() or "unknown"
    print(f"Likes recibidos (modo={mode}):")
    for idx, row in enumerate(posts, start=1):
        if not isinstance(row, dict):
            continue
        post_id = str(row.get("post_id", "")).strip()
        like_count = row.get("like_count")
        like_count_text = f"{like_count}" if like_count is not None else "?"
        print(f"- [{idx}] post_id={post_id} | like_count={like_count_text}")
        print(f"  {_shorten(str(row.get('text', '')), max_chars=150)}")

        users = row.get("liking_users")
        if isinstance(users, list) and users:
            labels: list[str] = []
            for user in users[:8]:
                if not isinstance(user, dict):
                    continue
                username = str(user.get("username", "")).strip()
                name = str(user.get("name", "")).strip()
                user_id = str(user.get("user_id", "")).strip()
                label = username or name or user_id
                if label:
                    labels.append(label)
            if labels:
                print(f"  usuarios: {', '.join(labels)}")


def _print_dms(result: dict[str, Any]) -> None:
    messages = result.get("messages", [])
    if not isinstance(messages, list) or not messages:
        print("No se pudieron obtener mensajes directos.")
        error = str(result.get("error", "")).strip()
        if error:
            print(f"Detalle: {error}")
        return

    mode = str(result.get("mode", "")).strip() or "unknown"
    print(f"Mensajes directos (modo={mode}): {len(messages)}")
    for idx, row in enumerate(messages, start=1):
        if not isinstance(row, dict):
            continue
        created_at = str(row.get("created_at", "")).strip() or "(sin fecha)"
        sender = str(row.get("sender_id", "")).strip() or "(sender desconocido)"
        print(f"- [{idx}] {created_at} | sender={sender}")
        print(f"  {_shorten(str(row.get('text', '')), max_chars=220)}")


def _print_create_post(result: dict[str, Any]) -> None:
    if str(result.get("status", "")) != "ok":
        print("No se pudo publicar el post.")
        error = str(result.get("error", "")).strip()
        if error:
            print(f"Detalle: {error}")
        return

    created = result.get("created_post") if isinstance(result.get("created_post"), dict) else {}
    post_id = str(created.get("post_id", "")).strip() or "(id no disponible)"
    text = str(created.get("text", "")).strip()
    print(f"Post publicado correctamente. id={post_id}")
    if text:
        print(f"Texto: {_shorten(text, max_chars=240)}")


def _infer_post_text_from_message(message: str) -> str:
    text = (message or "").strip()
    lowered = text.lower()

    if lowered.startswith("publica:"):
        return text.split(":", 1)[1].strip()
    if lowered.startswith("tweet:"):
        return text.split(":", 1)[1].strip()

    quoted = re.findall(r'"([^"]+)"', text)
    if quoted:
        return quoted[0].strip()
    return ""


def _run_intent(
    plan: IntentPlan,
    user_message: str,
    client: StdioMcpClient,
    available_tools: list[str],
    args: argparse.Namespace,
) -> dict[str, Any]:
    mcp_account = _env_value("MCP_ACCOUNT", default="")

    if plan.intent == "recent_posts":
        return {
            "intent": "recent_posts",
            "result": _fetch_recent_posts(
                client=client,
                available_tools=available_tools,
                mcp_account=mcp_account,
                limit=max(1, min(50, plan.limit)),
            ),
        }

    if plan.intent == "recent_received_likes":
        return {
            "intent": "recent_received_likes",
            "result": _fetch_recent_received_likes(
                client=client,
                available_tools=available_tools,
                mcp_account=mcp_account,
                posts_limit=max(1, min(50, plan.limit)),
                likes_per_post=max(1, min(100, args.max_likes_per_post)),
            ),
        }

    if plan.intent == "recent_dms":
        return {
            "intent": "recent_dms",
            "result": _fetch_recent_dms(
                client=client,
                available_tools=available_tools,
                mcp_account=mcp_account,
                limit=max(1, min(50, plan.limit)),
                enable_rest_fallback=bool(args.enable_dm_rest_fallback),
            ),
        }

    if plan.intent == "create_post":
        post_text = plan.post_text or _infer_post_text_from_message(user_message)
        return {
            "intent": "create_post",
            "result": _create_post(
                client=client,
                available_tools=available_tools,
                mcp_account=mcp_account,
                text=post_text,
            ),
        }

    return {
        "intent": "help",
        "result": {
            "status": "ok",
            "message": "help",
        },
    }


def _print_payload(payload: dict[str, Any]) -> None:
    intent = str(payload.get("intent", "")).strip()
    result = payload.get("result") if isinstance(payload.get("result"), dict) else {}

    if intent == "recent_posts":
        _print_posts(result)
        return
    if intent == "recent_received_likes":
        _print_likes(result)
        return
    if intent == "recent_dms":
        _print_dms(result)
        return
    if intent == "create_post":
        _print_create_post(result)
        return

    _print_help()


def main() -> None:
    args = parse_args()

    if args.max_posts <= 0:
        raise ValueError("--max-posts must be > 0")
    if args.max_dms <= 0:
        raise ValueError("--max-dms must be > 0")
    if args.max_likes_per_post <= 0:
        raise ValueError("--max-likes-per-post must be > 0")

    mcp_server_command = str(args.mcp_server_command).strip()
    if not mcp_server_command:
        raise ValueError("Missing MCP server command. Set --mcp-server-command or MCP_SERVER_COMMAND.")

    generator: Any | None = None
    if not args.disable_llm_router:
        try:
            generator = _build_generator(task=str(args.hf_task), model_id=str(args.hf_model_id))
        except Exception as exc:
            print(f"[warn] LLM router disabled ({exc})")
            generator = None

    print("X assistant chat listo.")
    print("Escribe peticiones como: 'mis ultimos posts', 'ultimos likes recibidos', 'ultimos DMs', '/post tu texto'.")
    print("Type 'exit' to quit.")

    with StdioMcpClient(
        command=mcp_server_command,
        startup_timeout_s=int(args.mcp_startup_timeout),
        request_timeout_s=int(args.mcp_request_timeout),
    ) as client:
        available_tools = client.list_tools()
        if not available_tools:
            print("[warn] MCP tools/list returned empty set.")

        while True:
            try:
                user_message = input("x-chat> ").strip()
            except EOFError:
                break

            if not user_message:
                continue
            if user_message.lower() in {"exit", "quit"}:
                break

            plan = _route_intent(
                message=user_message,
                default_limit=max(args.max_posts, args.max_dms),
                generator=generator,
                args=args,
            )

            payload = _run_intent(
                plan=plan,
                user_message=user_message,
                client=client,
                available_tools=available_tools,
                args=args,
            )

            if args.json_output:
                print(json.dumps(payload, indent=2, ensure_ascii=True))
            else:
                _print_payload(payload)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
