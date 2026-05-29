#!/usr/bin/env python3
"""切换当前 accessKey 绑定的项目：POST /openapi/session/change-project"""

import argparse
import json
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from _common import add_api_args, resolve_api_config, change_project, build_project_url


def main():
    parser = argparse.ArgumentParser(
        description="切换当前 accessKey 绑定的项目（后续创建会话将使用新项目）",
        epilog="""\
配置方式（优先级：命令行 > 环境变量 > ~/.libtv.json）:
  环境变量:  LIBTV_ACCESS_KEY, OPENAPI_IM_BASE / IM_BASE_URL
  配置文件:  ~/.libtv.json  { "access_key": "...", "base_url": "..." }

示例:
  python3 change_project.py
  python3 change_project.py --base-url https://other-api.example.com --access-key YOUR_KEY
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_api_args(parser)
    args = parser.parse_args()

    access_key, base_url = resolve_api_config(args)

    data = change_project(access_key=access_key, base_url=base_url)
    project_uuid = data.get("projectUuid", "")

    if not project_uuid:
        print("错误：未返回 projectUuid", file=sys.stderr)
        sys.exit(1)

    project_url = build_project_url(project_uuid)
    out = {
        "projectUuid": project_uuid,
        "projectUrl": project_url,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
