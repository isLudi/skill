"""Read the published BI pivot using the existing operator and its authentication."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from time import perf_counter
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import sys

from ...paths import SKILLS_ROOT
from ...integrations.push_platform import platform_operation

TZ = timezone(timedelta(hours=8))
DIMENSIONS = ("期次", "学部", "年级", "部门")
CONTROL_MS = 15_000
PANEL_MS = 30_000
PAINT_MS = 15_000


class ReadTrace:
    """Only fixed step names and elapsed times leave the dashboard reader."""

    def __init__(self):
        self.timings = {}

    @contextmanager
    def step(self, name):
        start = perf_counter()
        try:
            yield
        except Exception as error:
            if not hasattr(error, "dashboard_step"):
                error.dashboard_step = name
                error.step_elapsed_s = round(perf_counter() - start, 3)
                error.steps_s = dict(self.timings)
            raise
        self.timings[name] = round(perf_counter() - start, 3)

    def call(self, name, func, *args, **kwargs):
        with self.step(name):
            return func(*args, **kwargs)


class ReportError(ValueError):
    """Messages are safe to display. Do not forward raw platform errors."""


class TemporaryError(ReportError):
    """An incomplete transport response or a transient rendering problem."""


def require(condition, reason):
    if not condition:
        raise ReportError(reason)


def friday(day: date) -> str:
    return (day + timedelta(days=4 - day.weekday())).strftime("%Y%m%d期")


def current_period():
    return friday(datetime.now(TZ).date())


def render(config, period, values):
    names = config["report"]["departments"]
    require(set(values) == set(names), "三个学部的数据不完整")
    return "\n".join([f"【{config['channel']}】{period}",
                       *(f"{name}\u3000{values[name]}" for name in names)])


def filters(detail, source, channel):
    require(detail.get("unitId") == source["unit_id"] and detail.get("unitName") == source["unit_name"]
            and detail.get("modelId") == source["model_id"] and detail.get("unitType") == "u_pivot",
            "看板模块或模型已变化")
    fields = detail.get("unitFilterList") or []
    selections = {"期次": [], "年级": [], "渠道": [channel]}
    labels = [f["format"].get("displayFilterName") for f in fields]
    require(len(labels) == len(selections) and set(labels) == selections.keys(),
            "期次、年级或渠道筛选器缺失或重复")
    for key in ("fieldId", "filterUnitId"):
        ids = [f.get(key) for f in fields]
        require(all(ids) and len(set(ids)) == len(fields), "看板筛选器标识缺失或重复")
    result = []
    for f, label in zip(fields, labels):
        fmt = f["format"]
        require(fmt.get("condition") == "in" and fmt.get("orgParamType") == 2,
                "看板筛选方式有变化")
        values = selections[label]
        result.append(dict(paramId=f["fieldId"], filterUnitId=f["filterUnitId"], filterValue=values,
                           orgParamType=2, isSelectAll=int(not values)))
    return result


def columns(pivot, *names):
    """Resolve exact display labels against this response only. Never cache BI row keys."""
    result = {}
    for field in pivot["title"]:
        name = field.get("name")
        if name in names:
            require(name not in result and field.get("paramId"), f"表头{name}重复或无法读取")
            result[name] = str(field["paramId"])
    for name in names:
        require(name in result, f"缺少表头{name}")
    require(len(set(result.values())) == len(names), "多个表头指向同一列")
    return result


def parse_pivot(v, config, period):
    source = config["source"]
    label = source["metric"]
    require(v.get("unitId") == source["unit_id"] and v.get("unitName") == source["unit_name"],
            "取值结果所属模块不符")
    rows, page = v.get("data") or [], v.get("page") or {}
    require(rows and v.get("hasMore") is False and page.get("pageNo") == page.get("pageTotal") == 1
            and page.get("totalSize") == len(rows), "本周期次为空或学部行未完整返回")
    keys = columns(v, *DIMENSIONS, label)
    require(v["formatMap"][label]["decimalPlaces"] == 1, "退后单效显示精度有变化")
    expanded = v.get("pivotFilterValue") or []
    require(len(expanded) == 1 and len(expanded[0]) == 1
            and str(expanded[0][0].get("paramId")) == keys["期次"]
            and expanded[0][0].get("orgParamType") == 2
            and expanded[0][0].get("checkValue") == [period],
            "未正确展开本周期次")
    selected = config["report"]["departments"]
    seen, values = set(), {}
    for row in rows:
        if row.get(keys["期次"]) != period:
            continue
        name = row.get(keys["学部"])
        require(name and name not in seen
                and row.get(keys["年级"]) == row.get(keys["部门"]) == "",
                "出现错期、重复、汇总或下钻明细行")
        seen.add(name)
        if name not in selected:
            continue
        try:
            value = Decimal(str(row.get(keys[label])))
            require(value.is_finite(), f"{name}退后单效无效")
            values[name] = str(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        except InvalidOperation:
            raise ReportError(f"{name}退后单效缺失或无法解析") from None
    missing = [name for name in selected if name not in values]
    require(not missing, "缺少学部数据 " + "、".join(missing))
    return {name: values[name] for name in selected}


def capture(page, config, period, selected, value_api, trace):
    """Filter the published module once, then expand only the requested Friday."""
    from read_dashboard.capture import SELECTOR_BOX_SELECTOR, DROPDOWN_SELECTOR

    uid = config["source"]["unit_id"]
    unit = page.locator("#" + uid)
    trace.call("panel_mount", unit.scroll_into_view_if_needed, timeout=PANEL_MS)
    boxes = unit.locator(".g-filter-item-box")
    canvas = unit.locator("canvas")
    trace.call("canvas_visible", canvas.wait_for, state="visible", timeout=PANEL_MS)

    def matches(response, expanded=False):
        if response.url != value_api or response.request.method != "POST":
            return False
        body = response.request.post_data_json
        if body.get("id") != uid or body.get("isConfig") is True or body.get("publicFilterList"):
            return False
        if bool(body.get("pivotFilterValue")) != expanded:
            return False
        actual = body.get("filterList", [])
        return len(actual) == len(selected) and all(
            any(all(f.get(k) == v for k, v in expected.items()) for f in actual)
            for expected in selected)

    box = boxes.filter(has=page.get_by_text("渠道:", exact=True))
    selector = box.locator(SELECTOR_BOX_SELECTOR)
    require(trace.call("channel_default", selector.inner_text, timeout=CONTROL_MS).strip() == "全选",
            "渠道默认选择已变更")
    trace.call("channel_open", selector.click, timeout=CONTROL_MS)
    menu = page.locator(DROPDOWN_SELECTOR + ":visible").last
    trace.call("channel_search", menu.locator("input.big-data-input").first.fill, config["channel"],
               timeout=CONTROL_MS)
    option = menu.locator(f'[title="{config["channel"]}"]')
    trace.call("channel_option", option.wait_for, state="visible", timeout=CONTROL_MS)
    with trace.step("channel_response"):
        with page.expect_response(matches, timeout=PANEL_MS) as initial:
            trace.call("channel_select", option.click, timeout=CONTROL_MS)
            trace.call("channel_close", unit.locator("header").first.click, timeout=CONTROL_MS)
        summary = initial.value.json()["data"][uid]
    keys = columns(summary, "期次", "学部")
    indices = [i for i, row in enumerate(summary["data"])
               if row[keys["期次"]] == period and not row[keys["学部"]]]
    require(len(indices) == 1, "渠道内未找到唯一的当期期次")
    row_index = indices[0]

    # The pivot is a canvas, so use the returned period order and rendered grid.
    from .douyin_ocr import expand_position
    # Wait for painted cells, not a fixed network delay. A gray horizontal
    # rule ends the first collapsed period. It disappears when the rows merge.
    def painted(merged):
        page.wait_for_function("""([id, merged, row]) => {
            const c = document.getElementById(id)?.querySelector('canvas');
            if (!c) return false;
            const data = c.getContext('2d')?.getImageData(20, 61 + row*28, 80, 5).data;
            if (!data) return false;
            let line = false, beige = 0;
            for (let i=0; i<data.length; i+=320) {
                let gray = 0;
                for(let j=i; j<i+320; j+=4) {
                    if(data[j] >= 210 && data[j] < 235 && data[j+2] > data[j]) gray++;
                    if(data[j]-data[j+2] > 15 && data[j] > 220) beige++;
                }
                if(gray > 55) line = true;
            }
            return beige > 100 && line !== merged;
        }""", arg=[uid, merged, row_index], timeout=PAINT_MS, polling=100)
    trace.call("period_paint", painted, False)
    point = expand_position(trace.call("period_snapshot", canvas.screenshot, scale="css", timeout=CONTROL_MS))
    point["y"] += 28 * row_index
    trace.call("period_hover", canvas.hover, position=point, timeout=CONTROL_MS)
    # Bound the two-frame wait as well, even when rendering is throttled.
    trace.call("hover_paint", page.wait_for_function, "() => new Promise(done => "
               "requestAnimationFrame(() => requestAnimationFrame(() => done(true))))", timeout=PAINT_MS)
    with trace.step("expanded_response"):
        with page.expect_response(lambda r: matches(r, True), timeout=PANEL_MS) as expanded:
            trace.call("period_expand", canvas.click, position=point, timeout=CONTROL_MS)
        reply = expanded.value.json()
    require(reply.get("status") in (None, "success"), "展开学部失败")
    pivot = reply["data"][uid]
    checked = trace.call("fields_check", parse_pivot, pivot, config, period)
    page.mouse.move(0, 0)
    trace.call("expanded_paint", painted, True)
    screenshot = trace.call("expanded_snapshot", canvas.screenshot, scale="css", timeout=CONTROL_MS)
    return screenshot, checked, pivot


def read_live(config, period):
    start = perf_counter()
    trace = ReadTrace()
    # Keep the operator's environment, browser, login and read-only request path together.
    operator = str(SKILLS_ROOT / "usql-web-query-operator" / "scripts")
    if operator not in sys.path:
        sys.path.insert(0, operator)
    from read_dashboard.cli import build_parser
    from read_dashboard import profile
    from read_dashboard.constants import UNIT_VALUE_API
    from _shared.auth import ensure_authenticated
    from _shared.browser import import_playwright, launch_context
    from _shared.env import load_env_file
    from _shared.fs_utils import ensure_runtime
    from usql_web_query.query_auth import query_credentials, verify_query_identity

    source = config["source"]
    dashboard, unit = source["dashboard_id"], source["unit_id"]
    args = build_parser().parse_args(["profile-dashboard", "--dashboard-id", dashboard])
    load_env_file(args.env_file)
    args.username, args.password = query_credentials(args.env_file)
    require(bool(args.username and args.password), "缺少已登记的 USQL 查询身份")
    ensure_runtime([args.state_path.parent, args.artifacts_dir])
    url = profile.dashboard_url(dashboard)
    with platform_operation(), import_playwright()() as playwright:
        browser, context = trace.call("browser_launch", launch_context, playwright, args.state_path, False,
                                      args.browser_channel, args.executable_path)
        try:
            page = trace.call("open_page", context.new_page)
            page.set_viewport_size({"width": 2300, "height": 1250})
            # Never fetch other pivots' data in this isolated, read-only page.
            def only_target(route):
                request = route.request
                if request.method == "POST" and request.post_data_json.get("id") != unit:
                    route.abort("blockedbyclient")
                else:
                    route.continue_()

            page.route(UNIT_VALUE_API, only_target)
            # Reuse the published page's own replies when already available.
            replies = {}
            def remember(response):
                if response.url in (profile.DASHBOARD_CONFIG_API, profile.UNIT_DETAIL_API):
                    body = response.request.post_data_json or {}
                    if body.get("isConfig") is False and (body.get("id") == unit or body.get("dashboardId") == dashboard):
                        replies[response.url] = response

            page.on("response", remember)
            trace.call("open_dashboard", ensure_authenticated, page, args, context=context, target_url=url)
            trace.call("identity", verify_query_identity, page, args.username)
            loaded = perf_counter()
            config_reply = replies.get(profile.DASHBOARD_CONFIG_API)
            with trace.step("dashboard_config"):
                cfg = config_reply.json()["data"] if config_reply else profile.fetch_dashboard_config(page, dashboard)
            require(cfg.get("dashboardId") == dashboard and cfg.get("dashboardName") == source["dashboard_name"],
                    "线上看板身份不符")
            units = profile.extract_component_units(profile.parse_dashboard_html(cfg))
            matches = [u for u in units if u["component_name"] == source["unit_name"]]
            require(len(matches) == 1 and matches[0]["unit_id"] == unit and matches[0]["component_type"] == "u_pivot",
                    "同渠道转化数据对比透视表缺失或不唯一")
            unit_reply = replies.get(profile.UNIT_DETAIL_API)
            with trace.step("unit_detail"):
                detail = unit_reply.json()["data"] if unit_reply else profile.fetch_unit_detail(page, unit)
            selected = filters(detail, source, config["channel"])
            bound = perf_counter()
            png, checked, pivot = capture(page, config, period, selected, UNIT_VALUE_API, trace)
            captured = perf_counter()
            read_at = datetime.now(TZ).isoformat(timespec="seconds")
        finally:
            browser.close()
    from .douyin_ocr import read_png
    try:
        values = trace.call("ocr", read_png, png, config, period, live=True)
    except ReportError as exc:
        raise TemporaryError("截图暂时无法完整识别") from exc
    require(values == checked, "OCR 与同次看板返回的退后单效不一致，停止投递")
    period_column = columns(pivot, "期次")["期次"]
    return {"period": period, "values": values, "read_at": read_at, "ocr_verified": True,
            "timings_s": {"open": round(loaded-start, 2), "binding": round(bound-loaded, 2),
                          "pivot": round(captured-bound, 2), "ocr_and_close": round(perf_counter()-captured, 2)},
            "steps_s": trace.timings, "url": url, "task_ids": pivot.get("taskIds"),
            "row_count": sum(row[period_column] == period for row in pivot["data"])}
