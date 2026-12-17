"""Offline Playwright contract checks, using virtual directories and no customer files."""

import base64
import json
import mimetypes
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine
import station_rules


def main():
    calls, errors = [], []
    state = {"root": "/tmp/方寸工作站", "rules": [], "jobs": [], "logs": []}
    date = "2026-01-20T09:03:00"
    local = "http://127.0.0.1:41091"

    def post(action, body):
        calls.append((action, body))
        if action == "state":
            return state
        if action in ("save", "demo"):
            rule = station_rules.validate(body["rule"] if action == "save" else {
                "name": "试跑 / 订单", "mode": "pair", "pattern": "订单-*.csv",
                "right_pattern": "结算-*.csv", "steps": [{"id": "sheet_reconcile"}]
            })
            key = body.get("rule", {}).get("id") or "r" + str(len(state["rules"]) + 1)
            rule.update(id=key, inbox=state["root"] + "/" + key + "/inbox",
                        outbox=state["root"] + "/" + key + "/outbox", pending=0)
            state["rules"] = [rule] + [r for r in state["rules"] if r["id"] != key]
            return {**state, "saved": rule}
        if action == "toggle":
            state["rules"][0]["enabled"] = body["enabled"]
        elif action == "scan":
            state["jobs"] = [dict(id="j1", rule_name=state["rules"][0]["name"],
                                  rule_id=body["id"], status="failed", attempts=3,
                                  created=date, updated=date, error="模拟错误 <script>bad()</script>",
                                  result="", files=["<img src=x onerror=bad()>.png"])]
        elif action == "retry":
            state["jobs"][0].update(status="succeeded", attempts=4, error="", result="已处理.txt")
        elif action == "open":
            assert body["kind"] in ("inbox", "outbox")
        elif action == "archive":
            state["rules"] = [r for r in state["rules"] if r["id"] != body["id"]]
        else:
            raise AssertionError(action)
        state["logs"].insert(0, {"time":date,"message":f"本机记录 {action} <b>未执行</b>"})
        return state

    def intercept(route):
        req = route.request
        assert req.url.startswith(local + "/"), req.url
        path = urlsplit(req.url).path
        if path == "/station":
            return route.fulfill(path=ROOT/"static/station.html",content_type="text/html; charset=utf-8",
                                 headers={"Content-Security-Policy":"default-src 'self'; object-src 'none'; base-uri 'none'"})
        if path.startswith("/static/"):
            file = ROOT/"static"/Path(path).name
            return route.fulfill(path=file,content_type=mimetypes.guess_type(file)[0] or "application/octet-stream")
        if path == "/api/tools":
            return route.fulfill(json={"version":"2.0.0","tools":list(engine.TOOLS.values())})
        if path == "/api/station/result/j1":
            return route.fulfill(body="result",headers={"Content-Disposition":'attachment; filename="result.txt"'})
        assert req.method == "POST" and req.headers["x-fangcun"] == "1"
        assert req.headers["content-type"].startswith("application/json")
        try:
            return route.fulfill(json=post(path.split("/")[-1],req.post_data_json))
        except ValueError as exc:
            return route.fulfill(json={"error":str(exc)},status=400)

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM","/usr/bin/chromium"))
        page = browser.new_page(viewport={"width":1360, "height":900}, reduced_motion="reduce")
        page.set_default_timeout(5000)
        page.route("**/*",intercept)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
        page.goto(local+"/station")
        click = page.click

        def shot(name):
            if os.getenv("STATION_VISUAL"):
                img = page.screenshot(type="jpeg",quality=82)
                print(name+" "+base64.b64encode(img).decode("ascii"),flush=True)

        def fit():
            assert page.evaluate("""() => [document.documentElement, ...document.querySelectorAll('dialog[open],dialog[open] .editor-grid')].every(el=>el.scrollWidth <= el.clientWidth+1)""")

        expect(page.locator("#demo")).to_be_visible()
        assert not errors, errors
        shot("overview")
        click("[data-template='0']")
        expect(page.locator("#mode")).to_have_value("pair")
        page.fill("#ruleName","商户每周汇总")
        page.select_option("#triggerType","weekly")
        page.select_option("#weekday","3")
        page.fill("#triggerTime","10:00")
        page.fill("[data-key=fee_rate]","0.6")
        shot("editor")
        page.select_option("#addStep","file_rename")
        page.fill("[data-index='1'][data-key=prefix]","对账-")
        page.locator("[data-step='1'] .handle").drag_to(page.locator("[data-step='0'] .step-head"))
        expect(page.locator("[data-step='0']")).to_have_attribute("data-tool","file_rename")
        click("[data-step='0'] [aria-label=下移步骤]")
        expect(page.locator("[data-step='0']")).to_have_attribute("data-tool","sheet_reconcile")
        with page.expect_download() as dl:
            click("#exportFlow")
        exported = json.loads(dl.value.path().read_text(encoding="utf-8"))
        assert exported["steps"][1]["options"]["prefix"]=="对账-"
        page.fill("#pattern","不含星号")
        click("#saveRule")
        expect(page.locator("#editorError")).to_be_visible()
        page.fill("#pattern","订单-*.csv")
        click("#saveRule")
        expect(page.locator("#detail")).to_be_visible()
        assert state["rules"][0]["weekday"] == 3
        assert state["rules"][0]["steps"][0]["options"]["fee_rate"]=="0.6"
        click("#detail [data-open-dir=inbox]")
        click("#detail [data-close]")
        click("#rulesList [data-toggle]")
        expect(page.locator("#rulesList [data-toggle]")).to_have_attribute("aria-checked","false")
        click("#rulesList [data-edit]")
        page.fill("#ruleName","<b>规则名</b>")
        click("#saveRule")
        click("#detail [data-close]")
        assert len(state["rules"])==1
        shot("rules")
        page.once("dialog",lambda d:d.dismiss())
        click("#rulesList [data-scan]")
        assert not any(name=="scan" for name,_ in calls)
        page.once("dialog",lambda d:d.accept())
        click("#rulesList [data-scan]")
        click("[data-page=queue]")
        click("[data-job=j1]")
        expect(page.locator("#detailBody")).to_contain_text("模拟错误")
        assert not page.locator("#detailBody img,#detailBody script").count()
        click("#detail [data-retry]")
        with page.expect_download() as dl:
            click("#detail [data-result]")
        assert dl.value.path().read_text()=="result"
        click("#detail [data-close]")
        click("[data-page=logs]")
        expect(page.locator("#logList")).to_contain_text("retry")
        assert not page.locator("#logList b").count()
        click("[data-page=templates]")
        page.set_input_files("#flowFile",{"name":"test.json","mimeType":"application/json",
            "buffer":json.dumps(exported).encode()})
        expect(page.locator("#editor")).to_be_visible()
        page.set_viewport_size({"width":360,"height":780})
        fit()
        shot("mobile-editor")
        click("#editor [data-close]")
        click("#menu")
        click("[data-page=overview]")
        fit()
        shot("mobile")
        click("#demo")
        expect(page.locator("#detail")).to_be_visible()
        fit()
        click("#detail [data-close]")
        click("#menu")
        click("[data-page=rules]")
        page.once("dialog",lambda d:d.accept())
        click("[data-archive='r2']")
        expect(page.locator("#rulesList [data-rule]")).to_have_count(1)
        fit()
        click("#newRule")
        page.select_option("#addStep","receipt_ledger")
        expect(page.locator("#mode")).to_have_value("batch")
        expect(page.locator("[data-key=attach_text]")).to_be_visible()
        fit()
        assert all(any(name==target for name,_ in calls) for target in ("demo","open","scan","save","toggle","retry","archive"))
        assert not errors, errors
        browser.close()
    print("Station desktop and narrow layout checks passed.")


if __name__ == "__main__":
    main()
