"""回归：同步流程的可行动性（缺凭证/403/场景/精确命中/坏状态）。

这些用例不联网、不需要 teable 沙箱，靠 DATA_SYNC_FAKE_RESPONSE_FILE 注入响应。
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))   # 确保 import 到本目录模块，而非其它同名副本
BDG = SCRIPT_DIR / "bdg_meta.py"
PLAN = SCRIPT_DIR / "sync_plan.py"
INTERACTION = SCRIPT_DIR / "interaction.py"

SAMPLE_TABLES = {
    "code": 200,
    "message": "success",
    "data": {"tables": [
        {"id": "menu_set_qingteng_test_new", "name": "青藤-学员确期-test-new",
         "fileType": "DATA_SET_SQL", "children": []},
        {"id": "menu_set_qingteng_prod", "name": "青藤-学员确期",
         "fileType": "DATA_SET_SQL", "children": []},
    ]},
}


def clean_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("TEABLE_")}
    env.update(extra or {})
    env["PYTHONPATH"] = str(SCRIPT_DIR)
    return env


def run(script, args, env):
    return subprocess.run([sys.executable, str(script), *args],
                          env=env, capture_output=True, text=True, timeout=90)


def last_json(text):
    for line in reversed(text.strip().splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return None


class RouteErrorTests(unittest.TestCase):
    def test_forbidden_is_structured(self):
        """403 必须是可行动 JSON，而不是裸异常。"""
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "resp.json"
            fake.write_text(json.dumps({"code": "restricted_resource",
                                        "message": "Forbidden resource"}))
            env = clean_env({"HOME": tmp,
                             "TEABLE_ENDPOINT": "https://example.invalid",
                             "TEABLE_TOKEN": "offline",
                             "TEABLE_BASE_ID": "bseTESTBASE",
                             "TEABLE_CHAT_ID": "chtTESTCHAT",
                             "DATA_SYNC_FAKE_RESPONSE_FILE": str(fake),
                             "DATA_SYNC_STATE_DIR": tmp})
            out = run(BDG, ["meta-list", "--keyword", "青藤"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            self.assertEqual(payload.get("error"), "source_route_forbidden")
            self.assertTrue(payload.get("fixOptions"))
            self.assertEqual(payload.get("retryAllowed"), 1)
            self.assertEqual(out.returncode, 0)
            # forbidden 必须带可点的「重新授权」卡，且给出有效的 Teable OAuth 重登命令
            card = payload.get("interaction")
            self.assertIsNotNone(card, "forbidden 必须出重新授权卡，不能只甩文字")
            self.assertEqual(card.get("kind"), "source_route_error")
            labels = [o["label"] for o in card["payload"]["questions"][0]["options"]]
            self.assertTrue(any("重新授权" in x for x in labels), labels)
            self.assertIn("teable auth login", json.dumps(payload, ensure_ascii=False))

    def test_missing_cred_is_structured(self):
        """完全没有可用身份时也要给出修复选项。"""
        with tempfile.TemporaryDirectory() as tmp:
            env = clean_env({"DATA_SYNC_STATE_DIR": tmp, "HOME": tmp,
                             "TEABLE_BASE_ID": "bseTESTBASE",
                             "TEABLE_CHAT_ID": "chtTESTCHAT"})
            out = run(BDG, ["meta-list", "--keyword", "青藤"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            self.assertIn(payload.get("error"),
                          ("source_route_missing_cred", "source_route_upstream"))
            self.assertTrue(payload.get("fixOptions"))


class SourceSelectionTests(unittest.TestCase):
    def test_unique_exact_hit_still_shows_card_without_autolock(self):
        """唯一精确命中也必须出候选卡让用户点选，不得自动锁源。"""
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "tables.json"
            fake.write_text(json.dumps(SAMPLE_TABLES))
            env = clean_env({"TEABLE_ENDPOINT": "https://example.invalid",
                             "TEABLE_TOKEN": "offline",
                             "DATA_SYNC_FAKE_RESPONSE_FILE": str(fake),
                             "DATA_SYNC_STATE_DIR": tmp,
                             "TEABLE_BASE_ID": "bseTESTBASE",
                             "TEABLE_CHAT_ID": "chtTESTCHAT"})
            out = run(BDG, ["meta-list", "--keyword", "青藤-学员确期-test-new"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            self.assertNotIn("autoLocked", payload)
            self.assertEqual(payload.get("exactHitCount"), 1)
            self.assertIsNotNone(payload.get("interaction"), "唯一命中也要有候选卡供点选")
            self.assertEqual(payload["interaction"].get("kind"), "source")

    def test_candidate_card_has_no_sample(self):
        """选源阶段只展示元数据，不取样例（样例在预览节点读）。"""
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "tables.json"
            fake.write_text(json.dumps(SAMPLE_TABLES))
            env = clean_env({"TEABLE_ENDPOINT": "https://example.invalid",
                             "TEABLE_TOKEN": "offline",
                             "DATA_SYNC_FAKE_RESPONSE_FILE": str(fake),
                             "DATA_SYNC_STATE_DIR": tmp,
                             "TEABLE_BASE_ID": "bseTESTBASE",
                             "TEABLE_CHAT_ID": "chtTESTCHAT"})
            out = run(BDG, ["meta-list", "--keyword", "青藤"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            for dataset in payload.get("markerPayload", {}).get("datasets", []):
                self.assertEqual(dataset.get("sample"), {"columns": [], "rows": []})
                self.assertTrue(dataset.get("sampleDeferred"))

    def test_clues_come_from_results_not_preset_topics(self):
        """聚合选项的线索词必须来自结果元数据，而非预设业务词表。"""
        sys.path.insert(0, str(SCRIPT_DIR))
        import content_clarification as cc
        sources = [
            {"id": "a", "name": "华东大区销售明细", "enName": "east_sales", "description": ""},
            {"id": "b", "name": "华北大区销售明细", "enName": "north_sales", "description": ""},
            {"id": "c", "name": "支付退款流水", "enName": "pay_refund", "description": ""},
            {"id": "d", "name": "考勤打卡记录", "enName": "attendance", "description": ""},
        ]
        # 线索词来自字段元数据（字段名/说明），不是完整表名
        cache = {
            "a": [["华东大区", "销售金额"]], "b": [["华北大区", "销售金额"]],
            "c": [["支付状态", "退款金额"]], "d": [["考勤日期", "打卡记录"]],
        }
        parts = cc.groups(sources, cache)
        labels = [p[0] for p in parts if p[0]]
        self.assertTrue(labels, "应能从结果字段里聚合出线索词")
        self.assertTrue(any("销售" in x or "大区" in x for x in labels), labels)
        self.assertFalse(hasattr(cc, "TOPICS"), "不应再使用预设业务词表主导聚合")


class SceneTests(unittest.TestCase):
    def _state_env(self, tmp):
        return clean_env({"DATA_SYNC_STATE_DIR": tmp, "TEABLE_BASE_ID": "bseTESTBASE",
                          "TEABLE_CHAT_ID": "chtTESTCHAT"})

    def test_scene_does_not_bounce_back_to_base_pick_after_confirm(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = self._state_env(tmp)
            # 没有确认项目前必须停在 base-pick
            out = run(PLAN, ["status"], env)
            self.assertIn("base-pick", (last_json(out.stdout) or {}).get("nextCommand", ""))

            # 模拟用户已确认继承的项目后写入 base 节点
            seed = (
                "import sys; sys.path.insert(0, %r); "
                "import harness_state as hs, base_picker as bp; "
                "key=hs.get_isolation_key('bseTESTBASE'); "
                "state=hs.load_state_for_key(key, base_id='bseTESTBASE'); "
                "bp.set_base(state,'bseTESTBASE','Test Base',hs.version_stamp()); "
                "hs.save_state_for_key(key,state)"
            ) % str(SCRIPT_DIR)
            subprocess.run([sys.executable, "-c", seed], env=env,
                           capture_output=True, text=True, timeout=30, check=True)

            run(PLAN, ["scene", "--scene", "app"], env)
            out = run(PLAN, ["status"], env)
            status = last_json(out.stdout)
            self.assertIsNotNone(status, out.stdout + out.stderr)
            self.assertNotIn("base-pick", status.get("nextCommand", ""))

    def test_scene_inferred_from_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = self._state_env(tmp)
            out = run(PLAN, ["scene", "--infer-from-text", "帮我同步一下这个数据集"], env)
            payload = last_json(out.stdout)
            self.assertEqual(payload.get("scene"), "app")

    def test_scene_unknown_returns_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = self._state_env(tmp)
            out = run(PLAN, ["scene", "--infer-from-text", "嗯"], env)
            payload = last_json(out.stdout)
            self.assertTrue(payload.get("needsSceneCard"))


class BaseCardConsistencyTests(unittest.TestCase):
    def test_confirm_binding_and_snapshot_share_one_revision(self):
        """确认卡的 binding 必须与 baseCandidates.revision 同源，否则点选被误判为旧卡。"""
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "teable"
            fake.write_text(
                "#!/bin/sh\necho '{\"linked\":\"bseCONSIST\",\"candidates\":"
                "[{\"id\":\"bseCONSIST\",\"name\":\"一致性测试项目\"}]}'\n"
            )
            fake.chmod(0o755)
            node = Path(tmp) / "node"
            node.write_text("#!/bin/sh\necho '[]'\n")
            node.chmod(0o755)
            env = clean_env({
                "DATA_SYNC_STATE_DIR": tmp,
                "TEABLE_CHAT_SCOPE": json.dumps({"baseId": "bseCONSIST", "chatId": "chtCONSIST"}),
            })
            env["PATH"] = tmp + os.pathsep + env.get("PATH", "")

            out = run(PLAN, ["base-pick"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            card = payload["interaction"]
            pre = json.loads((Path(tmp) / "pre-base.json").read_text())
            self.assertEqual(card["binding"], pre["baseCandidates"]["revision"])

            question = card["payload"]["questions"][0]["question"]
            answer = run(INTERACTION, [
                "answer", "--revision", card["revision"], "--question", question,
                "--answer", "重选项目", "--answer-source", "tool",
            ], env)
            settled = last_json(answer.stdout)
            self.assertIsNotNone(settled, answer.stdout + answer.stderr)
            self.assertEqual(settled["action"], "base_reselect", settled)

            stale = run(INTERACTION, [
                "answer", "--revision", "wrong", "--question", question,
                "--answer", "重选项目", "--answer-source", "tool",
            ], env)
            clarified = last_json(stale.stdout)
            self.assertEqual(clarified["action"], "clarify")
            pre2 = json.loads((Path(tmp) / "pre-base.json").read_text())
            self.assertEqual(clarified["interaction"]["binding"], pre2["baseCandidates"]["revision"])
            self.assertEqual(clarified["interaction"]["revision"], pre2["interaction"]["revision"])


class PreviewGateTests(unittest.TestCase):
    def test_workbuddy_runtime_must_preview_before_filter(self):
        """非托管运行时（WorkBuddy）同样不能跳过字段表与筛选前样例。"""
        with tempfile.TemporaryDirectory() as tmp:
            env = clean_env({"DATA_SYNC_STATE_DIR": tmp, "TEABLE_BASE_ID": "bseTESTBASE",
                             "TEABLE_CHAT_ID": "chtTESTCHAT"})
            state = {
                "version": 2, "stage": "authorized",
                "base": {"baseId": "bseTESTBASE", "baseVersion": "v1"},
                "scene": "app", "sceneVersion": "v1",
                "source": {"id": "srcTEST"},
                "permission": {"status": "granted"},
                "profile": {"profileVersion": "v1", "syncType": "realtime",
                            "ready": True, "fields": []},
            }
            seed = (
                "import json, sys, os; sys.path.insert(0, %r); "
                "import harness_state as hs; "
                "key=hs.get_isolation_key('bseTESTBASE'); "
                "hs.save_state_for_key(key, %r)"
            ) % (str(SCRIPT_DIR), state)
            subprocess.run([sys.executable, "-c", seed], env=env,
                           capture_output=True, text=True, timeout=30, check=True)

            out = run(PLAN, ["status"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            self.assertIn("preview", payload.get("nextCommand", ""))
            self.assertNotIn("filter-entry", payload.get("nextCommand", ""))

    def test_base_create_command_rejects_without_pending_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = clean_env({"DATA_SYNC_STATE_DIR": tmp})
            out = run(INTERACTION, ["base-create", "--name", "测试项目"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            self.assertEqual(payload.get("action"), "clarify")
            self.assertIn("新增项目", payload.get("summary", ""))


class StateRecoveryTests(unittest.TestCase):
    def test_corrupt_state_is_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = clean_env({"DATA_SYNC_STATE_DIR": tmp, "TEABLE_BASE_ID": "bseTESTBASE",
                             "TEABLE_CHAT_ID": "chtTESTCHAT"})
            run(PLAN, ["scene", "--scene", "app"], env)
            victims = [p for p in Path(tmp).glob("*.json") if not p.name.endswith(".lock")]
            self.assertTrue(victims, "状态未落盘，无法验证自愈")
            for path in victims:
                path.write_text('{"broken": ')
            out = run(PLAN, ["status"], env)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIsNotNone(last_json(out.stdout))
            self.assertTrue(list(Path(tmp).glob("*.corrupt-*")), "坏状态没有被归档")

    def test_unreadable_state_does_not_block_writes(self):
        """旧行为：读坏后仍阻断保存，用户只能手工删；现在应能重建。"""
        with tempfile.TemporaryDirectory() as tmp:
            env = clean_env({"DATA_SYNC_STATE_DIR": tmp, "TEABLE_BASE_ID": "bseTESTBASE",
                             "TEABLE_CHAT_ID": "chtTESTCHAT"})
            out = run(PLAN, ["scene", "--scene", "app"], env)
            self.assertEqual(out.returncode, 0, out.stderr)
            for path in Path(tmp).glob("*.json"):
                if not path.name.endswith(".lock"):
                    path.write_text("{not json")
            out = run(PLAN, ["scene", "--scene", "app"], env)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIsNotNone(last_json(out.stdout))


class QuickStartTests(unittest.TestCase):
    def test_quick_start_surfaces_route_error(self):
        """quick-start 遇到取数拒绝也必须给结构化结果，不能退化成裸错误。"""
        with tempfile.TemporaryDirectory() as tmp:
            env = clean_env({"TEABLE_ENDPOINT": "https://example.invalid",
                             "TEABLE_TOKEN": "offline", "DATA_SYNC_STATE_DIR": tmp,
                             "TEABLE_BASE_ID": "bseTESTBASE", "TEABLE_CHAT_ID": "chtTESTCHAT",
                             "DATA_SYNC_FAKE_RESPONSE_FILE": str(Path(tmp) / "missing.json")})
            out = run(PLAN, ["quick-start", "--source", "青藤-学员确期-test-new",
                             "--text", "同步一下这个数据集"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            self.assertIn(payload.get("error"),
                          ("source_route_forbidden", "source_route_missing_cred",
                           "source_route_upstream"))
            self.assertTrue(payload.get("fixOptions"))

    def test_quick_start_infers_scene_and_locks_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "tables.json"
            fake.write_text(json.dumps(SAMPLE_TABLES))
            env = clean_env({"TEABLE_ENDPOINT": "https://example.invalid",
                             "TEABLE_TOKEN": "offline", "DATA_SYNC_STATE_DIR": tmp,
                             "TEABLE_BASE_ID": "bseTESTBASE", "TEABLE_CHAT_ID": "chtTESTCHAT",
                             "DATA_SYNC_FAKE_RESPONSE_FILE": str(fake)})
            out = run(PLAN, ["quick-start", "--source", "青藤-学员确期-test-new",
                             "--text", "同步一下这个数据集"], env)
            payload = last_json(out.stdout)
            self.assertIsNotNone(payload, out.stdout + out.stderr)
            steps = {row["step"]: row for row in payload.get("report", [])}
            self.assertEqual(steps.get("scene", {}).get("scene"), "app")
            if payload.get("ready"):
                self.assertEqual(steps.get("source", {}).get("status"), "locked")


class TokenRefreshTests(unittest.TestCase):
    def test_refresh_hits_oauth_token_endpoint_directly(self):
        """方案A：直连 /api/oauth/access_token 续期，不再跑 CLI 命令碰运气。"""
        sys.path.insert(0, str(SCRIPT_DIR))
        import bdg_meta as bm
        import unittest.mock as mock

        cfg = {"endpoint": "https://os.baijia.com",
               "oauth": {"accessToken": "old", "refreshToken": "r",
                         "clientId": "cid", "refreshExpiresAt": 9999999999999}}
        token_resp = {"access_token": "new", "refresh_token": "r2",
                      "expires_in": 3600, "refresh_expires_in": 2592000}
        calls = []

        class FakeResp:
            def read(self):
                return json.dumps(token_resp).encode()
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        def fake_open(req, timeout):
            calls.append(req)
            return FakeResp()

        class FakeOpener:
            def open(self, req, timeout):
                return fake_open(req, timeout)

        with mock.patch.object(bm, "_cli_config", return_value=cfg), \
             mock.patch.object(bm.urllib.request, "build_opener", return_value=FakeOpener()), \
             mock.patch("builtins.open", mock.mock_open()):
            changed = bm._cli_refresh_hint()

        self.assertTrue(changed, "换到新令牌应返回 True")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].full_url, "https://os.baijia.com/api/oauth/access_token")
        body = calls[0].data.decode()
        self.assertIn("grant_type=refresh_token", body)
        self.assertIn("refresh_token=r", body)
        self.assertEqual(cfg["oauth"]["accessToken"], "new")
        self.assertEqual(cfg["oauth"]["refreshToken"], "r2")

    def test_expiring_token_refreshes_before_request(self):
        """事前预防：令牌已过期/即将过期时，发请求前先续期。"""
        sys.path.insert(0, str(SCRIPT_DIR))
        import bdg_meta as bm
        import unittest.mock as mock

        oauth = {"accessToken": "expired", "expiresAt": 1, "refreshToken": "r"}
        with mock.patch.object(bm, "_cli_config", return_value={"oauth": oauth}), \
             mock.patch.object(bm, "_oauth_refresh", return_value=True) as refresh:
            changed = bm._cli_refresh_hint_if_expiring()
        self.assertTrue(changed)
        refresh.assert_called_once()

        far_future = {"accessToken": "valid", "expiresAt": 9999999999999, "refreshToken": "r"}
        with mock.patch.object(bm, "_cli_config", return_value={"oauth": far_future}), \
             mock.patch.object(bm, "_oauth_refresh", return_value=True) as refresh:
            changed = bm._cli_refresh_hint_if_expiring()
        self.assertFalse(changed, "令牌远未过期不应续期")
        refresh.assert_not_called()

    def test_request_retries_after_403_once(self):
        """403（过期 token 的真实表现）应触发刷新并用新 token 重试。"""
        sys.path.insert(0, str(SCRIPT_DIR))
        import bdg_meta as bm
        import unittest.mock as mock

        responses = [
            {"code": "forbidden", "message": "expired"},   # 旧 token
            {"code": 200, "data": {"ok": True}},             # 新 token
        ]

        def fake_raw(path, body, method, timeout, headers):
            return responses.pop(0)

        with mock.patch.object(bm, "_offline_response", return_value=None), \
             mock.patch.dict(os.environ, {"TEABLE_TOKEN": "platform-stub"}, clear=False), \
             mock.patch.object(bm, "_identities", return_value=[("cli-oauth", {"Authorization": "Bearer old"})]), \
             mock.patch.object(bm, "_raw_request", side_effect=fake_raw), \
             mock.patch.object(bm, "_cli_refresh_hint", return_value=True), \
             mock.patch.object(bm, "_cli_oauth_token", return_value="teable_new"):
            result = bm._teable_request("/api/sync/tables")

        self.assertEqual(result.get("code"), 200)
        self.assertEqual(len(responses), 0, "应重试并消耗掉第二次响应")


class ClarificationCardTests(unittest.TestCase):
    def test_option_description_lists_real_table_names(self):
        """澄清卡的每个范围选项必须列出真实表名，不能只给线索词。"""
        sys.path.insert(0, str(SCRIPT_DIR))
        import source_refinement as sr
        matches = [
            {"id": "a", "name": "LL业务线教室同步数据集", "enName": "classroom"},
            {"id": "b", "name": "LL业务线校区同步数据集", "enName": "campus"},
            {"id": "c", "name": "LL业务线课节详情信息同步数据集", "enName": "lesson"},
        ]
        parts = [("校区名称", ["a", "b", "c"])]
        # 直接复用 group_names 验证展示文本
        by_id = {s["id"]: s for s in matches}
        text = sr.group_names(parts[0][1], by_id)
        self.assertIn("LL业务线教室同步数据集", text)
        self.assertIn("LL业务线校区同步数据集", text)
        self.assertIn("LL业务线课节详情信息同步数据集", text)

    def test_clue_excludes_full_table_name(self):
        """完整表名（含数据集/同步等后缀）不应成为分组线索词。"""
        sys.path.insert(0, str(SCRIPT_DIR))
        import content_clarification as cc
        source = {"id": "a", "name": "LL业务线员工信息同步数据集",
                  "enName": "emp", "description": ""}
        clues = list(cc._clues(source, None))
        self.assertNotIn("业务线员工信息同步数据集", clues)
        self.assertNotIn("LL业务线员工信息同步数据集", clues)


class InteractionOptionTests(unittest.TestCase):
    """回归：字段/筛选优先给选项卡，不让用户手动输入。"""

    def test_doctor_text_output_has_interaction_json(self):
        doctor = SCRIPT_DIR / "doctor.py"
        with tempfile.TemporaryDirectory() as tmp:
            env = clean_env({"TEABLE_ENDPOINT": "https://example.invalid",
                             "DATA_SYNC_STATE_DIR": tmp, "TEABLE_BASE_ID": "bseTESTBASE"})
            out = run(doctor, [], env)
            self.assertIn("INTERACTION_JSON:", out.stdout + out.stderr)

    def _load(self, name):
        """按绝对路径加载模块，避免测试间 sys.modules 污染。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_field_card_over4_gives_options_with_inferred_first(self):
        ui = self._load("interaction")
        profile = {
            "profileVersion": "v1",
            "primaryKeyCandidate": "number",
            "fields": [
                {"name": "school_name", "showName": "学校名称", "type": "singleLineText"},
                {"name": "campus_name", "showName": "校区名称", "type": "singleLineText"},
                {"name": "number", "showName": "校区id", "type": "singleLineText"},
                {"name": "create_time", "showName": "创建时间", "type": "singleLineText"},
                {"name": "region", "showName": "地区", "type": "singleLineText"},
            ],
        }
        card = ui.field_card({"profile": profile}, "primary")
        self.assertEqual(card["kind"], "field", "候选>4也应给选项卡，不是 field_input")
        labels = [o["label"] for o in card["payload"]["questions"][0]["options"]]
        self.assertTrue(any("校区id" in x and "推断" in x for x in labels), labels)
        self.assertTrue(any("补充字段名" in x for x in labels), labels)

    def test_filter_entry_card_options_before_manual_input(self):
        """筛选入口卡必须是结构化选项卡，不超过 4 项。"""
        fe = self._load("filter_editor")
        profile = {"syncType": "scheduled", "fields": [
            {"name": "school_name", "showName": "学校名称", "type": "singleLineText", "description": ""},
            {"name": "campus_name", "showName": "校区名称", "type": "singleLineText", "description": ""},
            {"name": "campus_status_desc", "showName": "校区状态", "type": "singleLineText", "description": "状态"},
        ]}
        card = fe.direction_card(profile, lambda f: "text")
        # 兼容结构化卡（含 payload）与未加工选项列表
        raw = card.get("payload", {}).get("questions", [{}])[0].get("options") if "payload" in card else None
        if raw is None:
            raw = card.get("options") or []
        labels = [o["label"] if isinstance(o, dict) else o[0] for o in raw]
        self.assertTrue(any("按" in x for x in labels), labels)
        self.assertLessEqual(len(labels), 4)
        # 手动描述选项不应占据首位
        self.assertNotIn("描述想保留的行", labels[0])


class PreviewMappingCardTests(unittest.TestCase):
    """预览卡与映射卡必须自带完整内容，不能只依赖正文。"""

    def _load(self, name):
        # 之前 InteractionOptionTests 按路径加载过 interaction，先恢复 sys.modules 中的正确副本
        import importlib.util
        for dep in ('interaction', 'workflow', 'harness_state'):
            spec = importlib.util.spec_from_file_location(dep, SCRIPT_DIR / f"{dep}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[dep] = mod
            spec.loader.exec_module(mod)
        spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_preview_card_is_clean_and_points_to_body(self):
        """预览卡只放交互按钮；字段表与样例必须在正文，卡片问句指向正文。"""
        pn = self._load("preview_node")
        record = {"outcome": "sample", "fetchedAt": "t1"}
        fields = [
            {"name": "school_name", "showName": "学校名称", "type": "text", "description": "学校"},
            {"name": "campus_name", "showName": "校区名称", "type": "text", "description": "校区"},
        ]
        sample = {"columns": ["学校名称", "校区名称"], "rows": [["A学校", "B校区"]]}
        card = pn._card(record)
        q = card["payload"]["questions"][0]["question"]
        # 卡片问句简洁、指向上方内容，不含数据表格
        self.assertIn("见上方", q)
        self.assertNotIn("| ---", q)
        self.assertNotIn("B校区", q)
        self.assertLessEqual(len(card["payload"]["questions"][0]["options"]), 4)
        # 正文仍有完整字段表和样例
        body = pn._fields_text(fields) + '\n\n' + pn._sample_text(sample, len(fields))
        self.assertIn("school_name", body)
        self.assertIn("B校区", body)
        self.assertIn("筛选前样例", body)

    def test_mapping_card_is_clean_and_body_has_full_table(self):
        """映射卡只放交互按钮；完整映射清单在正文，卡片问句指向正文。"""
        mn = self._load("mapping_node")
        cols = [
            {"sourceFieldName": "school_name", "sourceFieldType": "text",
             "targetFieldName": "学校名称", "targetType": "text",
             "include": True, "role": "normal"},
            {"sourceFieldName": "number", "sourceFieldType": "text",
             "targetFieldName": "校区id", "targetType": "text",
             "include": True, "role": "uniqueKey"},
        ]
        card = mn.mapping_card(False, "bind")
        q = card["payload"]["questions"][0]["question"]
        self.assertIn("见上方", q)
        self.assertNotIn("| ---", q)
        self.assertNotIn("school_name", q)
        labels = [o["label"] for o in card["payload"]["questions"][0]["options"]]
        self.assertTrue(any("排除字段" in x for x in labels), labels)
        self.assertTrue(any("恢复全部字段" in x for x in labels), labels)
        # 正文表格含全部列
        body = mn.columns_text(cols)
        self.assertIn("school_name", body)
        self.assertIn("校区id", body)
        self.assertIn("| ---", body)

    def test_exclusion_card_never_offers_unique_key(self):
        mn = self._load("mapping_node")
        cols = [
            {"sourceFieldName": "number", "targetFieldName": "校区id",
             "include": True, "role": "uniqueKey"},
            {"sourceFieldName": "campus_name", "targetFieldName": "校区名称",
             "include": True, "role": "normal"},
        ]
        card = mn.exclusion_card(cols, "bind")
        labels = [o["label"] for o in card["payload"]["questions"][0]["options"]]
        self.assertFalse(any("number" in x for x in labels), labels)
        self.assertTrue(any("campus_name" in x for x in labels), labels)


class AppRecommendationTests(unittest.TestCase):
    """同步完成后必须出应用类型选择卡，不能只用文字建议。"""

    def _load(self, name):
        # 之前的测试类按路径加载过依赖，先恢复 sys.modules 中的正确副本
        import importlib.util
        for dep in ('interaction', 'workflow', 'harness_state'):
            spec = importlib.util.spec_from_file_location(dep, SCRIPT_DIR / f"{dep}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[dep] = mod
            spec.loader.exec_module(mod)
        spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod

    def test_recommend_card_uses_real_total_count_not_sample_size(self):
        """卡片行数必须用服务端真实总数，不能把 3 行样例说成全表 3 行。"""
        sa = self._load("suggest_app")
        header = ["学校名称", "校区名称", "校区状态"]
        rows = [["济南学校", "东城逸家校区", "启用"],
                ["长沙学校", "五矿Live校区", "启用"],
                ["西安学校", "世茂校区", "停用"]]
        card = sa.recommend_card_from_snapshot("tblTEST", header, rows, 248)
        self.assertEqual(card["kind"], "app_recommendation")
        q = card["payload"]["questions"][0]
        self.assertIn("248 行", q["question"])
        self.assertNotIn("3 行", q["question"])
        self.assertFalse(q.get("multiSelect"))
        labels = [o["label"] for o in q["options"]]
        self.assertEqual(labels, ["总览看板", "查询页", "业务跟进工具"])
        self.assertEqual(set(card["choices"]), set(labels))

    def test_recommend_card_never_uses_cli_record_get(self):
        """progress 已拿到数据后不能再二次取数；CLI Unauthorized 会导致不出卡。"""
        sa = self._load("suggest_app")
        src = (SCRIPT_DIR / "suggest_app.py").read_text(encoding="utf-8")
        fn = src.split("def recommend_card_from_snapshot")[1].split("def recommend_card(")[0]
        self.assertNotIn("subprocess", fn)
        self.assertNotIn("_run(", fn)
        self.assertNotIn("teable\", \"record", fn)

    def test_progress_recommendation_uses_snapshot_fields(self):
        """_app_recommendation 必须把 fields/rows/count 传给卡片生成函数。"""
        st = self._load("sync_task")
        record = {
            "tableId": "tblTEST",
            "tableUrl": "https://os.baijia.com/base/bseTEST/table/tblTEST",
            "snapshot": {"scene": "app"},
        }
        fields = [{"name": "学校名称"}, {"name": "校区状态"}]
        rows = [{"学校名称": "济南学校", "校区状态": "启用"}]
        rec = st._app_recommendation(record, "bseTEST", "scheduled", "success", 248,
                                     "match", fields, rows)
        self.assertIsNotNone(rec, "场景 app + 同步成功必须产出推荐")
        self.assertIsNotNone(rec.get("interaction"), "必须带可点的应用类型卡")
        self.assertEqual(rec["interaction"]["kind"], "app_recommendation")
        self.assertIn("248 行", rec["interaction"]["payload"]["questions"][0]["question"])

    def test_card_shown_when_task_just_created_no_rows_yet(self):
        """建单成功但任务还在后台跑（无行数）也必须出应用卡，不等同步完成。"""
        st = self._load("sync_task")
        record = {
            "tableId": "tblTEST",
            "tableUrl": "https://os.baijia.com/base/bseTEST/table/tblTEST",
            "snapshot": {"scene": "app"},
        }
        fields = [{"name": "学校名称"}, {"name": "校区状态"}, {"name": "校区id"}]
        # workflow_status=None, count=None：任务 INIT、后台运行中
        rec = st._app_recommendation(record, "bseTEST", "scheduled", None, None,
                                     "match", fields, [])
        self.assertIsNotNone(rec, "场景 app + 任务已建单必须出卡，不等首次同步完成")
        self.assertTrue(rec.get("building"), "应标记为同步中")
        card = rec.get("interaction")
        self.assertIsNotNone(card, "必须有可点的应用类型卡")
        q = card["payload"]["questions"][0]["question"]
        self.assertIn("数据正在同步中", q)
        self.assertIn("学校名称", q)          # 基于真实表结构
        self.assertNotIn("0 行", q)           # 不臆造行数
        self.assertNotIn("None", q)

    def test_card_not_shown_for_analytics_scene(self):
        """非应用场景不出应用卡。"""
        st = self._load("sync_task")
        record = {
            "tableId": "tblTEST",
            "tableUrl": "https://os.baijia.com/base/bseTEST/table/tblTEST",
            "snapshot": {"scene": "analytics"},
        }
        rec = st._app_recommendation(record, "bseTEST", "scheduled", "success", 10,
                                     "match", [{"name": "学校名称"}], [])
        self.assertIsNone(rec)


class AppUrlTests(unittest.TestCase):
    """创建应用后必须返回可点击地址，不能只给 appId。"""

    def _load(self, name):
        import importlib.util
        spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_app_links_editor_url_is_constructible(self):
        """平台内编辑器地址可从 baseId+appId 稳定拼出。"""
        sa = self._load("suggest_app")
        import unittest.mock as mock
        with mock.patch.object(sa, "_endpoint", return_value="https://os.baijia.com"), \
             mock.patch.object(sa, "_run", return_value=("[]", "")):
            links = sa._app_links("appdLehyUZrDv4VvrTe", "bsewp2g4wODu70MyZX2")
        self.assertEqual(links.get("editorUrl"),
                         "https://os.baijia.com/base/bsewp2g4wODu70MyZX2/app/appdLehyUZrDv4VvrTe")
        self.assertNotIn("accessUrl", links, "读不到发布地址时不能臆造")

    def test_app_links_reads_access_url_when_available(self):
        """发布地址从 app list 的真实字段读取，不猜域名。"""
        sa = self._load("suggest_app")
        import unittest.mock as mock
        # `teable app list` 真实结构是 {"success": true, "apps": [...]}
        listing = {"success": True, "apps": [
            {"id": "appdXXX", "previewUrl": "https://real.example/app"},
            {"id": "appOther", "previewUrl": "https://other.example/app"},
        ]}
        with mock.patch.object(sa, "_endpoint", return_value="https://os.baijia.com"), \
             mock.patch.object(sa, "_run", return_value=(json.dumps(listing), "")):
            links = sa._app_links("appdXXX", "bseTEST")
        self.assertEqual(links.get("accessUrl"), "https://real.example/app")
        self.assertIn("editorUrl", links)

    def test_create_app_attaches_url_on_success(self):
        """create 成功后结果必须带 appUrl/appUrlText。"""
        sa = self._load("suggest_app")
        import unittest.mock as mock

        def fake_run(args, timeout=180):
            if "create" in args:
                return (json.dumps({"success": True, "action": "create",
                                    "appId": "appdXXX"}), "")
            return ("[]", "")

        with mock.patch.object(sa, "_run", side_effect=fake_run), \
             mock.patch.object(sa, "_endpoint", return_value="https://os.baijia.com"), \
             mock.patch.object(sa, "_resolve_base_id", return_value="bseTEST"):
            r = sa.create_app("tblTEST", ["学校名称"], {}, "dashboard", "看板")
        self.assertTrue(r.get("success"))
        self.assertIn("appUrl", r)
        self.assertIn("editorUrl", r["appUrl"])
        self.assertIn("bseTEST", r["appUrlText"])
        self.assertIn("appdXXX", r["appUrlText"])


if __name__ == "__main__":
    unittest.main()
