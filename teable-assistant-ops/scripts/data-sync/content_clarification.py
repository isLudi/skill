"""Choose literal, user-facing content clues without silently dropping any source."""
from concurrent.futures import ThreadPoolExecutor
import re
import unicodedata

MAX_SCHEMA_LOOKUPS = 20
SCHEMA_WORKERS = 4
SCHEMA_TIMEOUT = 4
# 每轮最多给出 4 个按内容聚合的选项（外加「其他」），避免一次塞太多；
# 选项始终来自当前查询结果的真实元数据，不来自预设词表。
MAX_TERMS = 4

# 只用于过滤噪声词，绝不用预设业务词主导聚合；业务线索词一律从结果里提取。
GENERIC = {'test', '测试', '表', '数据', '版本', '流程', '全流程', '专用', 'id', 'name', 'value',
           'type', 'status', 'date', 'time', 'dt', 'created at', 'updated at', '名称', '编号', '时间',
           '描述', '字段', '状态', '信息', '明细', '列表', '记录', '详情', '基础', '维度', '指标',
           # 通用技术字段名不当作业务范围线索
           'create time', 'create_time', 'update time', 'update_time', 'createtime', 'updatetime',
           'created at', 'updated at', 'create date', 'update date', 'insert time', 'modify time',
           'user id', 'user_id', 'tenant id', 'tenant_id', 'org id', 'org_id', 'source', 'target',
           'created', 'updated', 'creator', 'updater', 'owner id', 'remark', 'comment', 'sort', 'order'}


def text(value):
    return ' '.join(value.split()) if isinstance(value, str) else ''


def normalize(value):
    value = unicodedata.normalize('NFKC', value).casefold()
    return ' '.join(re.findall(r'[^\W_]+', value))


def content_values(source):
    return [text(source.get(k)) for k in ('name', 'enName', 'description')]


def _schema(source_id, fetch_fields):
    try:
        raw = fetch_fields(source_id, timeout=SCHEMA_TIMEOUT)
        fields = raw.get('fields')
        if not isinstance(fields, list):
            return None
        return [row for f in fields if isinstance(f, dict)
                if (row := [v for k in ('name', 'showName', 'description') if (v := text(f.get(k)))])]
    except (RuntimeError, ValueError, AttributeError, TypeError, OSError):
        return None


def enrich(sources, cache, fetch_fields):
    # No first-N probe: either try all uncached candidates within budget, or use
    # the available metadata and ask for a clue. A failed lookup does not drop a row.
    ids = list(dict.fromkeys(s['id'] for s in sources if s.get('id') and s['id'] not in cache))
    if not ids or len(ids) > MAX_SCHEMA_LOOKUPS:
        return
    with ThreadPoolExecutor(max_workers=min(SCHEMA_WORKERS, len(ids))) as pool:
        cache.update(zip(ids, pool.map(lambda source_id: _schema(source_id, fetch_fields), ids)))


def matches_content(source, schema, clue):
    wanted = normalize(clue)
    values = content_values(source) + [v for row in schema or [] for v in row]
    return bool(wanted) and any(wanted in normalize(v) for v in values)


def _clues(source, schema):
    """从单个结果的名称/英文名/描述/字段名/字段说明里提取真实线索词。

    不做用途推断，不用预设业务词表；只取元数据里字面出现的词。
    源自身的完整名称不算线索（它只是回显，不是能区分候选的内容词）。
    """
    # 线索词只取字段名/字段说明（schema），不取 name/enName——
    # name 是完整表名，回显出来当分组标签既冗长又无区分力（用户看到的是
    # 「业务线员工信息同步数据集」这种整表名，而不是有用的内容线索）。
    values = [v for row in schema or [] for v in row]
    for value in values:
        for term in re.findall(r'[A-Za-z][A-Za-z_]{2,}|[㐀-鿿]{2,}', value):
            for prefix in ('全流程测试', '流程测试', '测试'):
                if term.startswith(prefix):
                    term = term[len(prefix):]
                    break
            key = normalize(term)
            tech_suffix = key.endswith(('id', 'time', 'date', 'code', 'type', 'url', 'ip'))
            dataset_name = len(term) >= 10 and any(
                mark in term for mark in ('同步数据集', '数据集', '信息同步', '一览表', '底表'))
            if (2 <= len(key) and len(term) <= 22 and key not in GENERIC
                    and not tech_suffix and not dataset_name):
                yield term


def groups(sources, cache):
    """把查询结果按「字面线索词」聚合成可点选的业务范围选项。

    每个选项 = 一个在若干候选元数据里共同出现的词，及命中该词的候选集合。
    只保留能区分候选的选项（覆盖面既不是全部、也不是孤立的单字噪声），按
    「覆盖面接近一半、命中数适中」评分排序，逐个剥离互不重叠的组；剩余候
    归入「其他」。这样每一轮都把真实结果聚成选项，让用户选下一步范围，
    逐轮收敛到 ≤4 个源为止。
    """
    ids = {s['id'] for s in sources}
    total = len(ids)
    index = {}
    for source in sources:
        for term in dict.fromkeys(_clues(source, cache.get(source['id']))):
            _, members = index.setdefault(normalize(term), (term, set()))
            members.add(source['id'])

    # 评分：覆盖面越接近一半越有区分力；短词/长串噪声降权。
    scored = []
    for label, members in index.values():
        size = len(members)
        if size >= total or size < 1:
            continue  # 覆盖全部的词无法区分；单候选且唯一词无聚合价值
        balance = 1.0 - abs(size - total / 2) / max(total / 2, 1)
        scored.append((balance, size, label, members))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

    parts = []
    remaining = set(ids)
    for _balance, _size, term, members in scored:
        if not members <= remaining:
            continue
        parts.append((term, sorted(members)))
        remaining.difference_update(members)
        if len(parts) == MAX_TERMS:
            break
    if parts and remaining:
        parts.append((None, sorted(remaining)))
    return parts
