#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将 .cursor/plans 中带 P1.1、P2.1 等编号的 todos（YAML frontmatter）同步为 Linear Issues。

依赖：LINEAR_API_KEY（优先读环境变量；若未设置则从仓库根目录 `.env` 加载，见下方 load_dotenv）
可选：LINEAR_TEAM_KEY、LINEAR_PROJECT_NAME 覆盖下方默认（须与 .cursor/rules 中项目配置一致）

用法：
  python scripts/sync_plan_to_linear.py
  python scripts/sync_plan_to_linear.py --plan .cursor/plans/xxx.plan.md --dry-run
  （或在 shell 中 export LINEAR_API_KEY=... 覆盖 .env）
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from typing import Any

LINEAR_API = "https://api.linear.app/graphql"

# 与 .cursor/rules/dev-workflow-linear-github.mdc 中「项目配置」保持一致时可改此处默认值
DEFAULT_TEAM_KEY = "NL2SQL"
DEFAULT_PROJECT_NAME = "智能问数"
DEFAULT_PLAN = ".cursor/plans/智能问数系统架构设计_146c996a.plan.md"

# 创建间隔，降低触发限频概率（秒）
CREATE_DELAY_SEC = 0.55

# 网络抖动 / SSL 中断时重试次数
GQL_MAX_ATTEMPTS = 6


def load_dotenv(env_path: str) -> None:
    """从 .env 加载 KEY=VALUE；不覆盖已在 os.environ 中设置的变量。"""
    if not os.path.isfile(env_path):
        return
    with open(env_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def load_frontmatter(raw: str) -> str:
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    parts = raw.split("---", 2)
    if len(parts) < 3:
        raise ValueError("未找到 YAML frontmatter（需要首尾 ---）")
    return parts[1]


def parse_todos(frontmatter: str) -> list[dict[str, str]]:
    """解析 Cursor plan 的 todos 列表项：id / content / status"""
    pattern = re.compile(
        r"^\s*-\s*id:\s*(\S+)\s*\n\s*content:\s*(.+?)\s*\n\s*status:\s*(\S+)\s*$",
        re.MULTILINE,
    )
    items: list[dict[str, str]] = []
    for m in pattern.finditer(frontmatter):
        items.append(
            {
                "id": m.group(1).strip(),
                "content": m.group(2).strip(),
                "status": m.group(3).strip(),
            }
        )
    if not items:
        raise ValueError("frontmatter 中未解析到任何 todo（预期 - id / content / status 结构）")
    return items


def gql(
    token: str,
    query: str,
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": token,
    }
    last_err: BaseException | None = None
    data: dict[str, Any] | None = None

    for attempt in range(GQL_MAX_ATTEMPTS):
        req = urllib.request.Request(
            LINEAR_API,
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            last_err = None
            break
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code in (429, 502, 503, 504) and attempt < GQL_MAX_ATTEMPTS - 1:
                time.sleep((2**attempt) * 0.5 + random.uniform(0, 1))
                last_err = e
                continue
            raise RuntimeError(f"Linear HTTP {e.code}: {err_body}") from e
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, OSError) as e:
            last_err = e
            if attempt < GQL_MAX_ATTEMPTS - 1:
                time.sleep(1.0 * (2**attempt) + random.uniform(0, 0.75))
                continue
            raise RuntimeError(
                f"连接 Linear API 失败（已重试 {GQL_MAX_ATTEMPTS} 次）: {e}"
            ) from e

    if data is None:
        raise RuntimeError(f"Linear API 无响应: {last_err}")

    if "errors" in data and data["errors"]:
        raise RuntimeError(f"Linear GraphQL 错误: {data['errors']}")
    return data.get("data") or {}


def get_team_id(token: str, team_key: str) -> str:
    q = """
    query Teams { teams { nodes { id key name } } }
    """
    data = gql(token, q)
    nodes = data.get("teams", {}).get("nodes") or []
    key_lower = team_key.strip().lower()
    for n in nodes:
        if (n.get("key") or "").lower() == key_lower:
            return n["id"]
    keys = [n.get("key") for n in nodes]
    raise RuntimeError(f'未找到 team key="{team_key}". 当前 teams keys: {keys}')


def get_project_id(token: str, team_id: str, project_name: str) -> str | None:
    # Linear Project 关联 teams（多对多），无单独 team 字段
    q = """
    query Projects { projects { nodes { id name teams { nodes { id } } } } }
    """
    data = gql(token, q)
    nodes = data.get("projects", {}).get("nodes") or []
    name = project_name.strip()

    def project_team_ids(proj: dict[str, Any]) -> list[str]:
        conn = proj.get("teams") or {}
        return [t["id"] for t in (conn.get("nodes") or []) if t.get("id")]

    for n in nodes:
        if n.get("name") == name and team_id in project_team_ids(n):
            return n["id"]
    # 名称唯一时按名称匹配
    for n in nodes:
        if n.get("name") == name:
            return n["id"]
    return None


def list_project_issue_titles(token: str, project_id: str) -> set[str]:
    q = """
    query Issues($projectId: ID!, $after: String) {
      issues(
        filter: { project: { id: { eq: $projectId } } }
        first: 100
        after: $after
      ) {
        pageInfo { hasNextPage endCursor }
        nodes { title }
      }
    }
    """
    titles: set[str] = set()
    after: str | None = None
    while True:
        data = gql(token, q, {"projectId": project_id, "after": after})
        conn = data.get("issues") or {}
        for node in conn.get("nodes") or []:
            t = (node.get("title") or "").strip()
            if t:
                titles.add(t)
        pi = conn.get("pageInfo") or {}
        if not pi.get("hasNextPage"):
            break
        after = pi.get("endCursor")
        if not after:
            break
    return titles


def list_team_issue_titles(
    token: str,
    team_id: str,
    max_pages: int = 80,
) -> set[str]:
    """未绑定项目时按团队拉取已有 Issue 标题，避免重复创建。"""
    q = """
    query TeamIssues($teamId: ID!, $after: String) {
      issues(
        filter: { team: { id: { eq: $teamId } } }
        first: 100
        after: $after
      ) {
        pageInfo { hasNextPage endCursor }
        nodes { title }
      }
    }
    """
    titles: set[str] = set()
    after: str | None = None
    pages = 0
    while pages < max_pages:
        pages += 1
        data = gql(token, q, {"teamId": team_id, "after": after})
        conn = data.get("issues") or {}
        for node in conn.get("nodes") or []:
            t = (node.get("title") or "").strip()
            if t:
                titles.add(t)
        pi = conn.get("pageInfo") or {}
        if not pi.get("hasNextPage"):
            break
        after = pi.get("endCursor")
        if not after:
            break
    return titles


def create_issue(
    token: str,
    team_id: str,
    project_id: str | None,
    title: str,
    description: str,
) -> dict[str, Any]:
    q = """
    mutation Create($input: IssueCreateInput!) {
      issueCreate(input: $input) {
        success
        issue { id identifier title url }
      }
    }
    """
    inp: dict[str, Any] = {
        "teamId": team_id,
        "title": title[:255],
        "description": description,
    }
    if project_id:
        inp["projectId"] = project_id
    data = gql(token, q, {"input": inp})
    return data.get("issueCreate") or {}


def main() -> int:
    parser = argparse.ArgumentParser(description="将 Cursor plan todos 同步到 Linear Issues")
    parser.add_argument(
        "--plan",
        default=DEFAULT_PLAN,
        help="plan 文件路径（相对仓库根或绝对路径）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只打印将创建的条目，不调用 API",
    )
    args = parser.parse_args()

    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    load_dotenv(os.path.join(root, ".env"))

    plan_path = args.plan if os.path.isabs(args.plan) else os.path.join(root, args.plan)
    if not os.path.isfile(plan_path):
        print(f"找不到计划文件: {plan_path}", file=sys.stderr)
        return 1

    with open(plan_path, encoding="utf-8") as f:
        raw = f.read()
    fm = load_frontmatter(raw)
    todos = parse_todos(fm)

    team_key = os.environ.get("LINEAR_TEAM_KEY", DEFAULT_TEAM_KEY).strip()
    project_name = os.environ.get("LINEAR_PROJECT_NAME", DEFAULT_PROJECT_NAME).strip()

    if args.dry_run:
        print(f"[dry-run] team_key={team_key} project={project_name}")
        print(f"[dry-run] 将同步 {len(todos)} 条:")
        for t in todos:
            print(f"  - {t['content']}")
        return 0

    token = (os.environ.get("LINEAR_API_KEY") or "").strip()
    if not token:
        print(
            "未设置 LINEAR_API_KEY。请任选其一：\n"
            "  1) 在仓库根目录创建 `.env`，写入 LINEAR_API_KEY=lin_api_...（可参考 .env.example）\n"
            "  2) 在终端设置环境变量（PowerShell: $env:LINEAR_API_KEY='...'）\n"
            "密钥在 Linear：Settings → API → Personal API keys",
            file=sys.stderr,
        )
        return 1

    team_id = get_team_id(token, team_key)
    project_id = get_project_id(token, team_id, project_name)
    if not project_id:
        print(
            f'警告: 未找到名为 "{project_name}" 的 Linear 项目（team 已解析）。'
            f"将创建**不属于项目**的 Issue；请在 Linear 中新建同名项目后重跑，或设置 LINEAR_PROJECT_NAME。",
            file=sys.stderr,
        )

    existing: set[str] = set()
    if project_id:
        existing = list_project_issue_titles(token, project_id)
    else:
        print("[info] 正在拉取团队已有 Issue 标题用于去重…", file=sys.stderr)
        existing = list_team_issue_titles(token, team_id)

    created = 0
    skipped = 0
    for item in todos:
        title = item["content"].strip()
        if not title:
            continue
        if title in existing:
            skipped += 1
            print(f"[skip] 已存在: {title[:80]}...")
            continue
        desc = (
            f"来自开发计划（自动同步）。\n\n"
            f"**Plan todo id:** `{item['id']}`\n"
            f"**Plan status:** `{item['status']}`\n"
            f"**源文件:** `{os.path.relpath(plan_path, root)}`\n"
        )
        res = create_issue(token, team_id, project_id, title, desc)
        if not res.get("success"):
            print(f"[fail] {title[:80]}... 响应: {res}", file=sys.stderr)
            return 1
        issue = res.get("issue") or {}
        created += 1
        ident = issue.get("identifier") or issue.get("id")
        print(f"[ok] {ident}: {title[:60]}...")
        existing.add(title)
        time.sleep(CREATE_DELAY_SEC)

    print(
        f"完成: 新建 {created} 条, 跳过 {skipped} 条（标题已在项目/团队内存在则跳过）。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
