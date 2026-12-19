"""测试项目确认 / 重选 / 新增：继承 CLI 绑定并无缝进入同步。"""
import contextlib
import os
import sys
import types
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)


def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(mod, key, value)
    sys.modules[name] = mod
    return mod


def _fresh(saved_state=None):
    for mod in ('base_picker', 'interaction', 'workflow', 'harness_state'):
        sys.modules.pop(mod, None)

    saved = saved_state if saved_state is not None else {}

    def load(key, base_id=None):
        return dict(saved.get(key) or {'version': 2, 'stage': None})

    def save(key, state, state_dir=None):
        saved[key] = dict(state)

    hs = _stub(
        'harness_state',
        version_stamp=lambda: 'v-test',
        get_isolation_key=lambda base_id='': base_id,
        workflow_lock=lambda key: contextlib.nullcontext(),
        load_state_for_key=load,
        save_state_for_key=save,
        invalidate_downstream=lambda state, node: state.pop('scene', None),
        scope_for=lambda base_id, key: {'baseId': base_id, 'isolationKey': key},
    )
    _stub(
        'workflow',
        next_command=lambda state: 'python3 scripts/data-sync/interaction.py scene',
        UI='python3 scripts/data-sync/interaction.py ',
        PLAN_BASE='python3 scripts/data-sync/sync_plan.py ',
    )
    _stub(
        'interaction',
        card=lambda kind, question, options, binding=None, header='': {
            'kind': kind,
            'revision': binding,
            'binding': binding,
            'question': question,
            'header': header,
            'options': options,
            'choices': {label: action for label, _, action in options},
            'payload': {'questions': [{'question': question, 'header': header,
                                       'options': [{'label': l, 'description': d}
                                                   for l, d, _ in options]}]},
        },
        workflow_identity=lambda state: 'stub-identity',
    )

    import base_picker as bp
    return bp, hs, saved


LINK_DATA = {
    'linked': 'bseLINKED001',
    'candidates': [
        {'id': 'bseLINKED001', 'name': '当前项目', 'role': 'owner'},
        {'id': 'bseP2', 'name': '项目二', 'role': 'creator'},
        {'id': 'bseP3', 'name': '项目三', 'role': 'commenter'},
    ],
}

OWNED_BASES = [
    {'id': 'bseLINKED001', 'name': '当前项目', 'spaceId': 'spcMINE', 'role': 'creator',
     'lastModifiedTime': '2026-01-01T00:00:00Z'},
    {'id': 'bseP2', 'name': '项目二', 'spaceId': 'spcMINE', 'role': 'owner',
     'lastModifiedTime': '2026-03-01T00:00:00Z'},
    {'id': 'bseP3', 'name': '项目三', 'spaceId': 'spcMINE', 'role': 'owner',
     'lastModifiedTime': '2026-02-01T00:00:00Z'},
    {'id': 'bseOTHER', 'name': '别人的项目', 'spaceId': 'spcOTHER', 'role': 'owner',
     'lastModifiedTime': '2026-12-01T00:00:00Z'},
    {'id': 'bseSHARED', 'name': '共享给我', 'spaceId': 'spcMINE', 'role': 'commenter',
     'lastModifiedTime': '2026-12-02T00:00:00Z'},
]


class TestInheritedProject(unittest.TestCase):
    def setUp(self):
        self.bp, self.hs, self.saved = _fresh()
        self.bp._teable_link_state = lambda: dict(LINK_DATA)
        self.bp._owned_space_ids = lambda: (['spcMINE'], {'spcMINE': '我的空间'})
        self.bp._base_list_pages = lambda: list(OWNED_BASES)
        self.bp._cli_link = lambda base_id: True
        self.bp._create_project = lambda name: ('bseNEW001', name)
        self.bp.check_create_permission = lambda base_id: (True, '')
        self._old_scope = os.environ.pop('TEABLE_CHAT_SCOPE', None)

    def tearDown(self):
        if self._old_scope is not None:
            os.environ['TEABLE_CHAT_SCOPE'] = self._old_scope

    def test_list_recent_bases_only_mine_and_sorted(self):
        result = self.bp.list_recent_bases()
        self.assertEqual([item['id'] for item in result], ['bseP2', 'bseP3', 'bseLINKED001'])
        self.assertEqual(result[0]['spaceName'], '我的空间')
        ids = {item['id'] for item in result}
        self.assertNotIn('bseOTHER', ids)   # 别人空间的项目
        self.assertNotIn('bseSHARED', ids)  # 本人仅被共享的项目

    def test_list_recent_bases_fallback_also_filters_owner(self):
        self.bp._owned_space_ids = lambda: ([], {})
        result = self.bp.list_recent_bases()
        self.assertEqual([item['id'] for item in result], ['bseLINKED001', 'bseP2'])

    def test_inherited_base_prefers_chat_scope(self):
        import json
        os.environ['TEABLE_CHAT_SCOPE'] = json.dumps(
            {'baseId': 'bseSCOPE001', 'chatId': 'chtTEST001'}
        )
        base_id, _, source = self.bp.inherited_base()
        self.assertEqual((base_id, source), ('bseSCOPE001', 'platform'))

    def test_inherited_base_uses_link_without_scope(self):
        base_id, name, source = self.bp.inherited_base()
        self.assertEqual((base_id, name, source), ('bseLINKED001', '当前项目', 'link'))

    def test_confirm_card_has_reselect_and_create(self):
        card = self.bp.base_confirm_card('bseLINKED001', '当前项目', 'link')
        self.assertEqual(card['kind'], 'base_confirm')
        self.assertEqual(len(card['options']), 3)
        labels = [option[0] for option in card['options']]
        self.assertEqual(labels[1], '重选项目')
        self.assertEqual(labels[2], '新增项目')
        self.assertEqual(card['choices']['重选项目']['action'], 'base_reselect')
        self.assertEqual(card['choices']['新增项目']['action'], 'base_create_start')

    def test_confirm_sets_state(self):
        state = {
            'baseInherited': {'baseId': 'bseLINKED001', 'baseName': '当前项目', 'source': 'link'}
        }
        result = self.bp.settle(
            state, 'bseLINKED001', 'bseLINKED001', 'base_confirm',
            {'action': 'base_confirm', 'baseId': 'bseLINKED001', 'baseName': '当前项目'},
            self.hs,
        )
        self.assertEqual(result['action'], 'base_set')
        self.assertEqual(self.saved['bseLINKED001']['base']['baseId'], 'bseLINKED001')

    def test_reselect_card_has_three_recent_and_create(self):
        card = self.bp.base_reselect_card(self.bp.list_recent_bases())
        self.assertEqual(card['kind'], 'base_reselect')
        self.assertEqual(len(card['options']), 4)
        labels = [option[0] for option in card['options']]
        self.assertTrue(labels[0].startswith('1. '))
        self.assertEqual(labels[-1], '新增项目')

    def test_reselect_pick_links_and_continues(self):
        linked = []

        def fake_link(base_id):
            linked.append(base_id)
            return True

        self.bp._cli_link = fake_link
        result = self.bp.settle(
            {}, 'bseLINKED001', 'bseLINKED001', 'base_reselect_pick',
            {'action': 'base_reselect_pick', 'baseId': 'bseP2', 'baseName': '项目二'},
            self.hs,
        )
        self.assertEqual(result['action'], 'base_set')
        self.assertEqual(linked, ['bseP2'])
        self.assertIn('scene', result['nextCommand'])
        self.assertEqual(self.saved['bseP2']['base']['baseName'], '项目二')

    def test_create_flow_links_and_continues(self):
        linked = []
        self.bp._cli_link = lambda base_id: linked.append(base_id) or True
        result = self.bp.settle(
            {}, 'bseLINKED001', 'bseLINKED001', 'input',
            {'action': 'input', 'text': 'LL业务线新项目'}, self.hs,
        )
        self.assertEqual(result['action'], 'base_set')
        self.assertIn('已新增并绑定项目', result['summary'])
        self.assertEqual(linked, ['bseNEW001'])
        self.assertEqual(self.saved['bseNEW001']['base']['baseName'], 'LL业务线新项目')

    def test_create_uses_text_input_not_choice_card(self):
        state = {}
        result = self.bp.settle(state, 'bseLINKED001', 'bseLINKED001',
                                'base_create_start', {'action': 'base_create_start'}, self.hs)
        self.assertEqual(result['action'], 'base_create')
        self.assertIsNone(result.get('interaction'), '新增项目不能再发选择卡')
        self.assertEqual(result['waitFor'], 'user_text')
        self.assertIn('项目名称', result['summary'])
        self.assertIn('pendingBaseCreate', state)
        self.assertNotIn('interaction', state)

    def test_create_text_back_and_cancel(self):
        state = {'pendingBaseCreate': {'revision': 'r'}}
        back = self.bp.settle(state, 'bseLINKED001', 'bseLINKED001', 'input',
                              {'action': 'input', 'text': '返回'}, self.hs)
        self.assertEqual(back['action'], 'base_reselect')
        cancel = self.bp.settle(dict(state), 'bseLINKED001', 'bseLINKED001', 'input',
                                {'action': 'input', 'text': '取消'}, self.hs)
        self.assertEqual(cancel['action'], 'base_cancel')

    def test_back_to_reselect(self):
        result = self.bp.settle({}, 'bseLINKED001', 'bseLINKED001',
                                'base_back_reselect', {'action': 'base_back_reselect'}, self.hs)
        self.assertEqual(result['action'], 'base_reselect')
        self.assertEqual(result['interaction']['kind'], 'base_reselect')

    def test_no_permission_rejects(self):
        self.bp.check_create_permission = lambda base_id: (False, '无权限')
        result = self.bp.settle(
            {}, 'bseLINKED001', 'bseLINKED001', 'base_reselect_pick',
            {'action': 'base_reselect_pick', 'baseId': 'bseP2', 'baseName': '项目二'},
            self.hs,
        )
        self.assertEqual(result['action'], 'base_reject')
        self.assertNotIn('bseP2', self.saved)

    def test_set_base_clears_downstream(self):
        state = {
            'base': {'baseId': 'bseOLD', 'baseName': 'Old', 'baseVersion': 'v1'},
            'scene': 'app',
            'createdHistory': [{'taskId': 't1'}],
        }
        self.bp.set_base(state, 'bseNEW', 'New', 'v2')
        self.assertEqual(state['base']['baseId'], 'bseNEW')
        self.assertNotIn('scene', state)
        self.assertEqual(state['createdHistory'], [{'taskId': 't1'}])


if __name__ == '__main__':
    unittest.main()
