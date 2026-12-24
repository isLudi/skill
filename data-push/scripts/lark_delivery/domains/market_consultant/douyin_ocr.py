"""Local preview of a PNG showing the expanded published pivot. Never sends."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .douyin_dashboard import ReportError, require


@lru_cache(maxsize=1)
def ocr_engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1, use_cls=False,
                    det_limit_type="max", det_limit_side_len=2600)


def expand_position(png):
    import cv2
    import numpy as np

    img = cv2.imdecode(np.frombuffer(png, dtype=np.uint8), cv2.IMREAD_COLOR)
    header = cv2.inRange(img, (188, 222, 241), (188, 222, 241))
    y = np.flatnonzero((header[:60, :240] > 0).sum(axis=1) > 75)
    require(len(y) in (26, 27, 28), "透视表行高或颜色已变化")
    x = np.flatnonzero(header[y, :130].any(axis=0))
    require(len(x) >= 90, "期次列未在画布左侧")
    # The published pivot draws the plus at a 17 px inset, on the first row.
    return {"x": int(x[0])+17, "y": int(y[-1])+15}


def read_image(path, config, period):
    return read_png(Path(path).read_bytes(), config, period)


def read_png(png, config, period, *, live=False):
    import cv2
    import numpy as np

    img = cv2.imdecode(np.frombuffer(png, dtype=np.uint8), cv2.IMREAD_COLOR)
    require(img is not None, "截图读取失败")
    # Use the actual table grid. The live panel, full desktop and Retina captures
    # have different widths, offsets and scroll positions.
    def spans(mask, minimum):
        indexes = np.flatnonzero(mask)
        return [(int(g[0]), int(g[-1]) + 1)
                for g in np.split(indexes, np.where(np.diff(indexes) > 1)[0] + 1)
                if len(g) >= minimum]

    green = cv2.inRange(img, (193, 236, 215), (193, 236, 215)) > 0
    beige = cv2.inRange(img, (188, 222, 241), (188, 222, 241)) > 0
    tables = []
    for top, bottom in spans(green.sum(axis=1) > 70, 16):
        left = spans(beige[top:bottom].any(axis=0), 20)
        right = spans(green[top:bottom].any(axis=0), 20)
        if len(left) == 4 and len(right) >= 3 and left[-1][1] < right[0][0]:
            tables.append((top, bottom, left, right))
    require(len(tables) == 1, "请使用原始 PNG，保留模块标题、筛选器、展开期次和完整退后单效列")
    top, bottom, left, right = tables[0]
    h = bottom - top + left[1][0] - left[0][1]
    scale = max(1, round(56 / h))
    engine = ocr_engine()

    def blocks(crop):
        data, _ = engine(cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC))
        return [(text.replace(" ", "").replace("：", ":"), (pts[0][1] + pts[2][1]) / (2 * scale))
                for pts, text, confidence in data or [] if confidence >= 0.90]

    def cell(bounds, y1, y2, pad=0):
        x1, x2 = bounds
        crop = img[y1:y2, x1+pad:x2-pad]
        ink = np.flatnonzero((crop.min(axis=2) < 110).any(axis=0))
        require(len(ink), "空单元格")
        margin = max(2, h // 7)
        crop = crop[:, max(0, ink[0]-margin):ink[-1]+margin+1]
        if pad:
            # Only the red numeric glyphs should survive grid lines and watermarks.
            _, g, r = cv2.split(crop.astype("int16"))
            crop = (255 - np.clip((r-g)*2, 0, 255)).astype("uint8")
            crop = cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR)
        if pad and scale > 1:
            crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        data, _ = engine(crop, use_det=False)
        require(data and len(data) == 1 and data[0][1] >= 0.94, "单元格 OCR 置信度不足")
        return data[0][0].strip()

    if not live:
        labels = [s for s, _ in blocks(img[max(0, top-4*h):top, max(0, left[0][0]-4):right[-1][1]])]
        require(any(s.rstrip("?？") == config["source"]["unit_name"] for s in labels)
                and "渠道:" + config["channel"] in labels and "年级:全选" in labels,
                "截图未能确认同渠道转化数据对比、抖音私信和全部年级")
        require(cell(left[0], top, bottom) == "期次" and cell(left[1], top, bottom) == "学部",
                "期次或学部表头不可辨认")
    matches = []
    for span in right:
        try:
            title = cell(span, top, bottom)
        except ReportError:
            continue
        if title == config["source"]["metric"]:
            matches.append(span)
    require(len(matches) == 1, "截图中退后单效列缺失或重复")
    metric = matches[0]
    x1, x2 = left[0]
    region = img[bottom:bottom+10*h if live else None, x1:x2]
    dates = [(s, bottom + cy) for s, cy in blocks(region) if re.fullmatch(r"\d{8}期", s)]
    centers = [cy for s, cy in dates if s == period]
    require(len(centers) == 1, "截图中缺少当周期次或期次重复")
    cy = centers[0]
    # Period cells span all their schools. Gray grid lines or a red user
    # annotation bound the merged cell, including when a later Friday is above it.
    b, g, r = cv2.split(region.astype("int16"))
    line = ((abs(r-b) < 14) & (g > 190) & (g < 244)) | ((r-g > 95) & (r > 200))
    edges = [bottom + int(y) for y in np.flatnonzero(line.mean(axis=1) > 0.77)]
    lo = max((y for y in edges if y < cy), default=bottom - 1) + 1
    hi = min((y for y in edges if y > cy), default=0)
    require(hi-lo >= 2.7*h and abs((hi+lo)/2-cy) < h*0.28
            and sum(lo < y < hi for _, y in dates) == 1, "当期未完全展开或合并单元格边界不清")
    a, z = left[1]
    schools = blocks(img[lo:hi, a:z])
    values = {}
    for name in config["report"]["departments"]:
        ys = [lo + round(y) for s, y in schools if s == name]
        require(len(ys) == 1, f"截图中{name}缺失或重复")
        y = ys[0]
        value = cell(metric, y-round(h*0.36), y+round(h*0.36), round(h*0.19))
        require(re.fullmatch(r"-?\d+\.\d", value), f"{name}的退后单效不是一位小数")
        values[name] = value
    return values
