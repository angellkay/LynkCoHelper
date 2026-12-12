# -*- coding: utf-8 -*-
"""领克App 每日数据统计入口：只查询 Co积分与能量体，不执行签到或分享。"""
import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from lynkco_common import mask_sensitive
from lynkco_login import load_token
from lynkco_notify import (
    _extract_flow_details,
    _flow_growth_total,
    build_markdown_report,
    send_telegram_notification,
)
from lynkco_serverchan import send_serverchan_notification
from lynkco_sign import LynkCoSignClient

EP_MY_ENERGY = "/app/energy/myEnergy"
EP_MEMBER_INFO = "/app/member/service/memberInFo"
EP_ENERGY_GRADE_INFO = "/app/user/privilegePackage/energyGradeInfo"
EP_ENERGY_GROWTH_FLOW = "/app/energy/growth/flow"
EP_TASK_LIST = "/up/api/v1/userReward/getTaskList"
ENERGY_HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "energy_history.json")


def get_my_energy(client: LynkCoSignClient) -> dict:
    return client._request("GET", EP_MY_ENERGY).json()


def get_member_info(client: LynkCoSignClient) -> dict:
    return client._request("GET", EP_MEMBER_INFO).json()


def get_energy_grade_info(client: LynkCoSignClient) -> dict:
    return client._request("GET", EP_ENERGY_GRADE_INFO).json()


def get_energy_growth_flow(client: LynkCoSignClient) -> dict:
    return client._request(
        "GET",
        EP_ENERGY_GROWTH_FLOW,
        params={"pageSize": 50, "pageNum": 1},
    ).json()


def get_task_list(client: LynkCoSignClient) -> dict:
    """只读查询签到任务进度，不执行任务。"""
    return client._request("GET", EP_TASK_LIST).json()


def _load_energy_history() -> list:
    try:
        with open(ENERGY_HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _save_energy_history(history: list) -> None:
    with open(ENERGY_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[-7:], f, ensure_ascii=False, indent=2)


def update_energy_history(growth_delta) -> list:
    if growth_delta is None:
        return _load_energy_history()
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    history = [x for x in _load_energy_history() if x.get("date") != today]
    history.append({"date": today, "growth": growth_delta})
    history = history[-7:]
    _save_energy_history(history)
    return history


def run_daily_statistics(token: str) -> dict:
    """只调用只读查询接口，禁止调用签到、分享等写操作。"""
    client = LynkCoSignClient(token)
    result = {
        "energy_after": get_my_energy(client),
        "member_after": get_member_info(client),
        "energy_grade_after": get_energy_grade_info(client),
        "continue_info": client.get_continue_days(),
        "task_list": get_task_list(client),
    }
    try:
        result["energy_growth_flow"] = get_energy_growth_flow(client)
    except Exception as e:
        result["energy_growth_flow"] = {"error": str(e)}
    return result


def run_and_notify() -> dict:
    token = load_token()
    print("=== 执行每日数据统计（仅查询 Co积分与能量体）===")
    result = run_daily_statistics(token)

    try:
        flow_details = _extract_flow_details(result.get("energy_growth_flow") or {})
        daily_growth = _flow_growth_total(flow_details)
        result["daily_growth"] = daily_growth
        result["energy_history"] = update_energy_history(daily_growth)
    except Exception as e:
        print(f"[警告] 保存能量体历史失败: {e}")
        result["daily_growth"] = None
        result["energy_history"] = _load_energy_history()

    print(json.dumps(mask_sensitive(result), ensure_ascii=False, indent=2))

    markdown_body = build_markdown_report(result)
    print("\n=== 推送内容预览 ===")
    print(markdown_body)

    notify_results = {}
    try:
        notify_results["telegram"] = send_telegram_notification(
            title="领克App · 每日数据统计",
            markdown_body=markdown_body,
        )
    except Exception as e:
        print(f"[警告] Telegram 推送失败: {e}")
        notify_results["telegram"] = {"skipped": True, "error": str(e)}

    try:
        notify_results["serverchan"] = send_serverchan_notification(
            title="领克App · 每日数据统计",
            markdown_body=markdown_body,
        )
    except Exception as e:
        print(f"[警告] Server酱推送失败: {e}")
        notify_results["serverchan"] = {"skipped": True, "error": str(e)}

    print("\n=== 推送结果 ===")
    print(json.dumps(mask_sensitive(notify_results), ensure_ascii=False, indent=2))
    result["notify_result"] = notify_results
    return result


def main():
    try:
        run_and_notify()
    except RuntimeError as e:
        print(f"[错误] {e}")
        sys.exit(1)
    except Exception as e:
        print(f"[错误] 统计失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
