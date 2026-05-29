"""agent-im OpenAPI 公共模块：创建会话、查询会话（鉴权为 Authorization: Bearer <access_key>）

配置优先级（高 → 低）：
  1. 命令行参数  --access-key / --base-url
  2. 环境变量    LIBTV_ACCESS_KEY / OPENAPI_IM_BASE / IM_BASE_URL
  3. 配置文件    ~/.libtv.json 或 ./.libtv.json（就近原则，当前目录优先）
"""

import json
import os
import sys
import urllib.request
import urllib.error
import argparse

# ── 默认值 ────────────────────────────────────────────────────────────────────
_DEFAULT_BASE = "https://im.liblib.tv"

# 项目画布地址前缀，拼上 projectId 即项目地址
PROJECT_CANVAS_BASE = "https://www.liblib.tv/canvas?projectId="


def build_project_url(project_id: str) -> str:
    """根据 projectId（即 projectUuid）拼接项目画布地址"""
    if not project_id:
        return ""
    return PROJECT_CANVAS_BASE + project_id.strip()


# ── 配置加载 ──────────────────────────────────────────────────────────────────

def _find_config_file() -> str:
    """在当前目录、用户主目录依次查找 .libtv.json，返回第一个存在的路径，否则返回空字符串。"""
    candidates = [
        os.path.join(os.getcwd(), ".libtv.json"),
        os.path.join(os.path.expanduser("~"), ".libtv.json"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ""


def _load_config_file(path: str) -> dict:
    """读取并解析 JSON 配置文件，出错时静默返回空字典。"""
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def load_config() -> dict:
    """
    加载全局配置（仅从文件和环境变量），返回 {"access_key": ..., "base_url": ...}。
    命令行参数由各脚本自行覆盖（调用 resolve_api_config）。
    """
    cfg_path = _find_config_file()
    file_cfg = _load_config_file(cfg_path)

    access_key = (
        os.environ.get("LIBTV_ACCESS_KEY")
        or file_cfg.get("access_key", "")
        or file_cfg.get("accessKey", "")
        or ""
    )
    base_url = (
        os.environ.get("OPENAPI_IM_BASE")
        or os.environ.get("IM_BASE_URL")
        or file_cfg.get("base_url", "")
        or file_cfg.get("baseUrl", "")
        or _DEFAULT_BASE
    )
    return {"access_key": access_key, "base_url": base_url}


def add_api_args(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """
    向 ArgumentParser 注入通用 API 配置参数，供所有脚本复用。
    """
    group = parser.add_argument_group(
        "API 配置",
        "可通过命令行参数、环境变量或 ~/.libtv.json 配置（优先级：命令行 > 环境变量 > 配置文件）",
    )
    group.add_argument(
        "--access-key",
        default="",
        metavar="KEY",
        help="Bearer 鉴权 Key（覆盖 LIBTV_ACCESS_KEY 环境变量及配置文件）",
    )
    group.add_argument(
        "--base-url",
        default="",
        metavar="URL",
        help=f"API 根地址（覆盖 OPENAPI_IM_BASE/IM_BASE_URL 环境变量及配置文件，默认 {_DEFAULT_BASE}）",
    )
    return parser


def resolve_api_config(args: argparse.Namespace) -> tuple[str, str]:
    """
    根据已解析的命令行参数合并配置，返回 (access_key, base_url)。
    命令行参数优先级最高，其次是环境变量，最后是配置文件。
    """
    cfg = load_config()
    access_key = getattr(args, "access_key", "") or cfg["access_key"]
    base_url = getattr(args, "base_url", "") or cfg["base_url"]

    if not access_key:
        print(
            "错误：未提供 access key。请通过以下任一方式配置：\n"
            "  1. 命令行参数  --access-key <KEY>\n"
            "  2. 环境变量    LIBTV_ACCESS_KEY=<KEY>\n"
            "  3. 配置文件    ~/.libtv.json  { \"access_key\": \"<KEY>\" }",
            file=sys.stderr,
        )
        sys.exit(1)

    return access_key, base_url


# ── 模块级默认配置（向后兼容，供直接 import 的代码使用） ───────────────────────
_default_cfg = load_config()
ACCESS_KEY: str = _default_cfg["access_key"]
IM_BASE: str = _default_cfg["base_url"]

# 仅在未通过命令行/配置文件提供时才报错（向后兼容行为）
if not ACCESS_KEY:
    # 不在此处 sys.exit，让各脚本通过 resolve_api_config 统一处理
    pass


# ── HTTP 工具 ─────────────────────────────────────────────────────────────────

def _headers(access_key: str = "") -> dict:
    key = access_key or ACCESS_KEY
    return {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def api_post(path: str, body: dict, *, access_key: str = "", base_url: str = "") -> dict:
    """POST 请求 agent-im OpenAPI"""
    base = (base_url or IM_BASE).rstrip("/")
    url = f"{base}{path}"
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers=_headers(access_key),
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8") if e.fp else ""
        print(f"API 错误 {e.code}: {err_body}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"网络错误: {e.reason}", file=sys.stderr)
        sys.exit(1)


def api_get(path: str, *, access_key: str = "", base_url: str = "") -> dict:
    """GET 请求 agent-im OpenAPI"""
    base = (base_url or IM_BASE).rstrip("/")
    url = f"{base}{path}"
    req = urllib.request.Request(url, method="GET", headers=_headers(access_key))
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8") if e.fp else ""
        print(f"API 错误 {e.code}: {err_body}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"网络错误: {e.reason}", file=sys.stderr)
        sys.exit(1)


# ── 业务函数（支持显式传入 access_key / base_url） ────────────────────────────

def create_session(
    session_id: str = "",
    message: str = "",
    *,
    access_key: str = "",
    base_url: str = "",
) -> dict:
    """
    创建会话或向已有会话发消息。
    返回 data: { projectUuid, sessionId }。
    """
    body = {}
    if session_id:
        body["sessionId"] = session_id
    if message:
        body["message"] = message
    resp = api_post("/openapi/session", body, access_key=access_key, base_url=base_url)
    return resp.get("data", {})


def query_session(
    session_id: str,
    after_seq: int = 0,
    *,
    access_key: str = "",
    base_url: str = "",
) -> dict:
    """
    查询会话消息列表。
    返回 data: { messages: [...] }。
    """
    path = f"/openapi/session/{session_id}"
    if after_seq > 0:
        path += f"?afterSeq={after_seq}"
    resp = api_get(path, access_key=access_key, base_url=base_url)
    return resp.get("data", {})


def change_project(*, access_key: str = "", base_url: str = "") -> dict:
    """
    切换当前 accessKey 绑定的项目（调用 libtv 切换项目，后续 create_session 将使用新项目）。
    返回 data: { projectUuid }。
    """
    resp = api_post("/openapi/session/change-project", {}, access_key=access_key, base_url=base_url)
    return resp.get("data", {})
