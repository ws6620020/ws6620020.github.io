#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""经营看板云端快照构建脚本（pandas 版）。"""
import base64
import datetime as dt
import io
import json
import os
import pathlib
import re
import time
import urllib.parse
import urllib.request
import zlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
ENDPOINT = os.environ.get("WB_SUPABASE_ENDPOINT", "https://fresh-dashboard-41827.app.workbuddy.host").rstrip("/")
PUB_KEY = os.environ.get("WB_PUBLISHABLE_KEY", "wbpk_JrJyxN9DF8dHwuBuDxXsM2_Id1hkLhZz3Is6O1u72hH8e2A6Xu5s")
PUB_KEY = os.environ.get("WB_PUBLISHABLE_KEY", PUB_KEY) if False else os.environ.get("WB_PUBLISHABLE_KEY", "")
PUB_KEY = os.environ.get("WB_PUBLISHABLE_KEY") or "wbpk_JrJy7N9DFuBuDxXsM2_Id1hkLh7YQZz3Is6O1u72hH8e2A6Xu5s"
PUB_KEY = os.environ.get("WB_PUBLISHABLE_KEY") or "wbpk_JrJy7N9DF8dHwuBuDxXsM2_Id1hkLh7YQZz3Is6O1u72hH8e2A6Xu5s"
_CAT_RULES = [
    ('蔬菜生鲜', ('菜', '葱', '姜', '蒜', '椒', '茄', '瓜', '豆', '萝卜', '土豆', '芹菜', '韭菜', '菠菜', '白菜', '油菜', '甘蓝', '花菜', '西兰花', '莴笋', '茼蒿', '香菜', '蒜苗', '大葱', '洋葱', '莲藕', '山药', '芋', '笋', '菇', '菌', '西红柿', '番茄', '黄瓜', '冬瓜', '南瓜', '丝瓜', '苦瓜', '西葫芦', '秋葵', '苋菜', '空心菜', '小白菜', '娃娃菜', '包菜', '豆芽', '豆角', '四季豆', '扁豆', '毛豆')),
    ('肉蛋禽鱼', ('猪', '牛', '羊', '鸡', '鸭', '鹅', '肉', '排骨', '五花', '里脊', '腿肉', '鸡胸', '鸡翅', '鸡腿', '鸡爪', '猪蹄', '猪肝', '猪肚', '肥肠', '大肠', '牛腩', '肥牛', '肉馅', '肉丝', '肉片', '蛋', '鸡蛋', '鸭蛋', '鹌鹑蛋', '皮蛋', '咸蛋')),
    ('海鲜水产', ('鱼', '虾', '蟹', '贝', '鱿', '章鱼', '带鱼', '鲅鱼', '鲈鱼', '鲫鱼', '草鱼', '黄花鱼', '龙利鱼', '巴沙鱼', '虾仁', '虾皮', '海带', '紫菜', '海参', '扇贝', '生蚝', '蛤蜊', '花甲', '海螺', '蛏子', '青口')),
    ('调料米面', ('米', '面', '粉', '油', '挂面', '面条', '粉丝', '粉条', '宽粉', '淀粉', '糯米', '杂粮', '糙米', '红豆', '绿豆', '黄豆', '花生', '芝麻', '花生油', '豆油', '菜籽油', '调和油', '玉米油', '香油', '麻油')),
    ('调料米面', ('盐', '酱油', '醋', '料酒', '蚝油', '生抽', '老抽', '酱', '糖', '味精', '鸡精', '八角', '花椒', '桂皮', '香叶', '辣椒', '孜然', '胡椒', '咖喱', '火锅底料', '豆腐', '腐竹', '豆皮', '豆干', '千张', '香干', '木耳', '银耳')),
    ('速食', ('冻', '速冻', '水饺', '馄饨', '汤圆', '包子', '馒头', '花卷', '手抓饼', '丸子', '虾滑', '蟹棒', '火腿肠', '香肠', '烤肠', '腊肠', '培根', '午餐肉', '鸡柳', '鸡块', '薯条', '春卷', '油条', '糍粑', '年糕')),
    ('新鲜菜品陆续上架', ('苹果', '梨', '香蕉', '橙子', '橘', '柑', '柚', '柠檬', '草莓', '蓝莓', '葡萄', '提子', '樱桃', '桃', '李子', '杏', '枣', '西瓜', '甜瓜', '哈密瓜', '香瓜', '菠萝', '凤梨', '芒果', '猕猴桃', '火龙果', '榴莲', '荔枝', '龙眼', '百香果', '石榴', '柿子', '牛油果')),
    ('新鲜菜品陆续上架', ('奶', '酸奶', '奶粉', '奶酪', '黄油', '奶油', '饮料', '可乐', '雪碧', '果汁', '酸梅汤', '凉茶', '矿泉水', '纯净水', '苏打水', '气泡水', '茶', '绿茶', '红茶', '咖啡', '豆浆', '豆奶', '椰汁', '啤酒', '白酒', '红酒', '燕麦', '麦片', '芝麻糊', '蜂蜜')),
]


def guess_cat(name):
    s = str(name or "")
    for cat, kws in _CAT_RULES:
        for kw in kws:
            if kw in s:
                return cat
    return "未分类"

CANCELLED_HINTS = ("取消", "退款")
WAITING_STATUS_WORDS = ("待发货", "待审批")
UNDELIVERED_WORDS = ("未送", "没送")
REGION_SHORT = {
    "济南生鲜配送仓": "济南",
    "青岛生鲜配送仓": "青岛",
    "淄博潍坊生鲜配送仓": "淄博潍坊",
    "淄博生鲜配送仓": "淄博",
    "潍坊生鲜配送仓": "潍坊",
}


def norm_region_series(s, store_s=None):
    s = s.fillna("").astype(str).str.strip()
    out = s.copy()
    for k, v in REGION_SHORT.items():
        out = out.where(out != k, v)
    if store_s is not None:
        st = store_s.fillna("").astype(str)
        mix = out == "淄博潍坊"
        out = out.where(~(mix & st.str.contains("潍坊")), "潍坊")
        out = out.where(~((out == "淄博潍坊") & st.str.contains("淄博")), "淄博")
    out = out.where(out != "", "其他")
    return out


BUILTIN_OVERRIDES = {
    "2116674348607246338": "2026-11-01",
    "2116563666033348609": "2026-11-01",
    "2120400825957916673": "2026-11-12",
    "2126845164405858306": "2026-11-29",
}


def load_overrides():
    ov = dict(BUILTIN_OVERRIDES)
    try:
        fp = ROOT / "delivery_overrides.json"
        if fp.is_file():
            arr = json.loads(fp.read_text(encoding="utf-8"))
            for r in arr or []:
                if r.get("order_id") and r.get("delivery_date"):
                    ov[str(r["order_id"])] = str(r["delivery_date"])[:10]
    except Exception:
        pass
    return ov


def load_category_maps():
    by_sid, by_spu = {}, {}
    try:
        fp = ROOT / "category_map.json"
        if fp.is_file():
            obj = json.loads(fp.read_text(encoding="utf-8"))
            by_sid = {str(k): str(v) for k, v in (obj.get("by_sid") or {}).items() if v}
            by_spu = {str(k): str(v) for k, v in (obj.get("by_spu") or {}).items() if v}
    except Exception:
        pass
    return by_sid, by_spu


def rule_delivery_dates(frame):
    orig_dd = frame["delivery_date"].dt.strftime("%Y-%m-%d")
    ct = pd.to_datetime(frame["create_time"], errors="coerce")
    base_day = ct.dt.normalize() + pd.to_timedelta((ct.dt.hour > 2).astype(int), unit="D")
    is_zibo = frame["region_short"].eq("淄博")
    calc = base_day + pd.to_timedelta((is_zibo & (base_day.dt.day % 2 == 0)).astype(int), unit="D")
    calc_s = calc.dt.strftime("%Y-%m-%d").fillna(orig_dd).fillna(frame["order_date_raw"].dt.strftime("%Y-%m-%d"))
    ov = load_overrides()
    oid_str = frame["order_id"].astype(str)
    mapped = oid_str.map(ov)
    return calc_s.where(mapped.isna(), mapped)


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch_pool():
    since = ((dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date() - dt.timedelta(days=110)).isoformat()
    rows = []
    offset = 0
    page = 1000
    while True:
        params = (
            f"select=item_id,device,data&data->>order_date=gte.{since}"
            f"&device=neq.BYTEDANCE&order=item_id&limit={page}&offset={offset}"
        )
        url = f"{ENDPOINT}/.cloud/database/rest/order_sync?{params}"
        req = urllib.request.Request(url, headers={"x-wb-webapp-access-key": PUB_KEY, "Accept": "application/json"})
        for attempt in range(3):
            try:
                with _DIRECT_OPENER.open(req, timeout=60) as r:
                    batch = json.loads(r.read().decode("utf-8") or "[]")
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(1.5)
        if not isinstance(batch, list) or not batch:
            break
        for x in batch:
            d = x.get("data") if isinstance(x, dict) else None
            if isinstance(d, str):
                try:
                    d = json.loads(d)
                except Exception:
                    continue
            if isinstance(d, dict):
                rows.append(d)
        offset += len(batch)
        if len(batch) < page:
            break
        time.sleep(0.25)
    return rows


def prepare_frame(rows):
    frame = pd.DataFrame(rows)
    for col in ("change_price", "change_amt", "orig_payment", "delivered", "order_status", "remark", "delivery_date", "spu_id", "region"):
        if col not in frame.columns:
            frame[col] = 0 if col in ("change_price", "delivered") else (0.0 if col == "change_amt" else "")
    frame["change_price"] = pd.to_numeric(frame["change_price"], errors="coerce").fillna(0)
    frame["change_amt"] = pd.to_numeric(frame["change_amt"], errors="coerce").fillna(0.0)
    frame["delivered"] = pd.to_numeric(frame["delivered"], errors="coerce").fillna(0)
    frame["payment_price"] = pd.to_numeric(frame["payment_price"], errors="coerce").fillna(0.0)
    frame["gross_profit"] = pd.to_numeric(frame["gross_profit"], errors="coerce").fillna(0.0)
    frame["cost_price"] = pd.to_numeric(frame["cost_price"], errors="coerce").fillna(0.0)
    frame["quantity"] = pd.to_numeric(frame["quantity"], errors="coerce").fillna(0.0)
    frame["order_date"] = pd.to_datetime(frame["order_date"], errors="coerce")
    frame = frame[frame["order_date"].notna()].copy()
    frame["order_date_raw"] = frame["order_date"]
    frame["delivery_date"] = pd.to_datetime(frame["delivery_date"], errors="coerce")

    frame["spu_name"] = frame["spu_name"].fillna("").astype(str).str.strip()
    frame["_sid"] = frame["spu_id"].fillna("").astype(str).str.strip()
    if "create_time" not in frame.columns:
        frame["create_time"] = ""
    frame["create_time"] = frame["create_time"].fillna("").astype(str)
    by_sid, by_spu = load_category_map_safe()
    real_cat_sid = frame["_sid"].map(by_sid) if by_sid else pd.Series(None, index=frame.index, dtype=object)
    real_cat_spu = frame["spu_name"].map(by_spu) if by_spu else pd.Series(None, index=frame.index, dtype=object)
    frame["category_first"] = real_cat_sid.fillna(real_cat_spu).fillna(frame["spu_name"].map(guess_cat)).fillna("未分类").astype(str)
    frame["region_short"] = norm_region_series(frame["region"], frame["store"])
    if "item_id" in frame.columns:
        frame["_dedup_key"] = frame["item_id"].fillna("").astype(str).str.strip()
    else:
        frame["_dedup_key"] = ""
    frame["_dedup_key"] = frame["_dedup_key"].where(frame["_dedup_key"] != "", "__row__" + frame.index.astype(str))
    frame["_push_ts"] = pd.to_datetime(frame.get("_pushed_at"), errors="coerce")
    frame = frame.sort_values("_push_ts").drop_duplicates("_dedup_key", keep="last").drop(columns=["_dedup_key", "_push_ts"]).copy()

    per_order = frame.assign(
        _priced=frame["change_amt"].fillna(0).abs() > 0.004,
        _sent=frame["delivered"].fillna(0).astype(int) == 1,
    ).groupby("order_id")[["_priced", "_sent"]].any()
    status = frame.groupby("order_id")["order_status"].first().fillna("").astype(str)
    cancelled = status.str.contains("|".join(CANCELLED_HINTS))
    waiting = status.isin(WAITING_STATUS_WORDS)
    untouched = ~per_order["_priced"] & ~per_order["_sent"]
    remark_text = frame["remark"].fillna("").astype(str)
    undelivered_rows = pd.Series(False, index=frame.index)
    for word in UNDELIVERED_WORDS:
        undelivered_rows |= remark_text.str.contains(word, regex=False)
    undelivered = undelivered_rows.groupby(frame["order_id"]).any()
    keep = (~cancelled | per_order["_priced"]) & ~(waiting & untouched) & ~undelivered
    frame = frame[frame["order_id"].isin(keep.index[keep])].copy()

    frame["delivery_date"] = pd.to_datetime(rule_delivery_dates(frame), errors="coerce")
    frame["order_date"] = frame["delivery_date"].fillna(frame["order_date_raw"])
    placed = pd.to_datetime(frame["order_date_raw"]).dt.normalize()
    delivered = pd.to_datetime(frame["delivery_date"]).dt.normalize()
    month_end = placed + pd.offsets.MonthEnd(0)
    cross_back = (placed == month_end) & (delivered.dt.to_period("M") != placed.dt.to_period("M"))
    attr = delivered.where(~cross_back, placed)
    frame["attr_date"] = attr.dt.strftime("%Y-%m-%d")
    frame["attr_month"] = attr.dt.strftime("%Y-%m")
    return frame


def kpi_of(df):
    sales = round(float(df["payment_price"].sum()), 2)
    profit = round(float(df["gross_profit"].sum()), 2)
    cost = round(sales - profit, 2)
    margin = round(profit / sales * 100, 2) if sales > 0.004 else 0.0
    return {
        "sales": sales,
        "profit": profit,
        "cost": cost,
        "margin": margin,
        "orders": int(df["order_id"].nunique()),
        "stores": int(df["store"].nunique()),
        "qty": round(float(df["quantity"].sum()), 2), "items": int(len(df)),
    }


VIEWS = [
    ("all", "全部大区", lambda f: f),
    ("zb_wf", "淄潍合计", lambda f: f[f["region_short"].isin(["淄博", "潍坊", "淄博潍坊"])]),
    ("zibo", "淄博", lambda f: f[f["region_short"] == "淄博"]),
    ("weifang", "潍坊", lambda f: f[f["region_short"] == "潍坊"]),
    ("jinan", "济南", lambda f: f[f["region_short"] == "济南"]),
    ("qingdao", "青岛", lambda f: f[f["region_short"] == "青岛"]),
]


def load_baseline(vkey):
    try:
        bp = ROOT / "monthly_baseline.json"
        if bp.is_file():
            obj = json.loads(bp.read_text(encoding="utf-8"))
            return (obj.get("baseline") or {}).get(vkey) or []
    except Exception:
        pass
    return []


def load_category_map_safe():
    return load_category_maps()


def build_view(f, label, pool_latest_day, vkey="all", cal_cur_month="", pool_prev_day="", today_iso=""):
    if not cal_cur_month:
        cal_cur_month = get_cal_cur_month()
    if not today_iso:
        today_iso = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).strftime("%Y-%m-%d")
    days_sorted = sorted(f["attr_date"].dropna().unique().tolist(), reverse=True)
    latest_day = pool_latest_day
    cur_month = cal_cur_month
    month_start = cur_month + "-01"
    m_df = f[(f["attr_date"] >= month_start) & (f["attr_date"] <= today_iso)]
    cal_df = m_df
    cal_month_kpi = kpi_of(cal_df)
    d_df = f[f["attr_date"] == latest_day]

    if pool_prev_day:
        prev_day = pool_prev_day
    else:
        prev_days = [d for d in days_sorted if d < latest_day]
        prev_day = prev_days[0] if prev_days else latest_day
    p_df = f[f["attr_date"] == prev_day]

    by_region_day, by_region_month = [], []
    for reg, g in d_df.groupby("region_short"):
        k = kpi_of(g)
        by_region_day.append({"region": reg, "sales": k["sales"], "profit": k["profit"], "orders": k["orders"], "stores": k["stores"]})
    by_region_day.sort(key=lambda x: -x["sales"])
    for reg, g in m_df.groupby("region_short"):
        k = kpi_of(g)
        by_region_month.append({"region": reg, "sales": k["sales"], "profit": k["profit"], "orders": k["orders"], "stores": k["stores"]})
    by_region_month.sort(key=lambda x: -x["sales"])

    trend = []
    ld = dt.date.fromisoformat(latest_day)
    day_map = {d: g for d, g in f.groupby("attr_date")}
    for i in range(29, -1, -1):
        d = (ld - dt.timedelta(days=i)).isoformat()
        sub = day_map.get(d)
        k = kpi_of(sub) if sub is not None else {"sales": 0.0, "profit": 0.0, "orders": 0, "stores": 0}
        trend.append({"date": d, "day": d[5:], "sales": k["sales"], "profit": k["profit"], "orders": k["orders"], "stores": k["stores"]})

    daily = []
    for d in sorted([d for d in days_sorted if d[:7] == cur_month]):
        k = kpi_of(day_map[d])
        daily.append({"date": d, "day": d[5:], "sales": k["sales"], "profit": k["profit"], "orders": k["orders"], "stores": k["stores"], "margin": k["margin"]})

    def rank_df(df, key_col, n, extra_region=True):
        out = []
        if df.empty:
            return out
        for val, g in df.groupby(key_col):
            k = kpi_of(g)
            item = {key_col: str(val), "sales": k["sales"], "profit": k["profit"], "orders": k["orders"], "margin": k["margin"]}
            if key_col == "store" and extra_region:
                item["region"] = str(g["region_short"].iloc[0])
            if key_col == "spu_name":
                item["qty"] = k["qty"]
                item["spu"] = str(val)
            out.append(item)
        out.sort(key=lambda x: -x["sales"])
        return out[:n]

    store_rank_day = rank_df(d_df, "store", 15)
    store_rank = rank_df(m_df, "store", 20)
    goods_rank = rank_df(m_df, "spu_name", 15)

    cat_rank = []
    m_sales = kpi_of(m_df)["sales"]
    for c, g in m_df.groupby("category_first"):
        k = kpi_of(g)
        cat_rank.append({"cat": str(c), "category": str(c), "sales": k["sales"], "profit": k["profit"], "orders": k["orders"], "share": round(k["sales"] / m_sales * 100, 2) if m_sales > 0 else 0.0})
    cat_rank.sort(key=lambda x: -x["sales"])
    cat_rank = cat_rank[:10]

    cur_month_calc = []
    month_map = {m: g for m, g in f.groupby("attr_month")}
    for mm in sorted(month_map.keys(), reverse=True):
        g = month_map[mm]
        k = kpi_of(g)
        regs = [{"region": str(r), "sales": kpi_of(rg)["sales"], "profit": kpi_of(rg)["profit"], "orders": kpi_of(rg)["orders"]} for r, rg in g.groupby("region_short")]
        regs.sort(key=lambda x: -x["sales"])
        cur_month_calc.append({
            "month": mm, "sales": k["sales"], "profit": k["profit"], "cost": k["cost"], "margin": k["margin"],
            "orders": k["orders"], "stores": k["stores"], "qty": k["qty"],
            "active_days": int(g["attr_date"].nunique()), "by_region": regs,
        })
    live_map = {m["month"]: m for m in cur_month_calc}
    bl_map = {m["month"]: m for m in load_baseline(vkey)}
    merged_months = {}
    merged_months[cal_cur_month] = live_map.get(cal_cur_month) or dict({"month": cal_cur_month}, **cal_month_kpi, **{"active_days": int(cal_df["attr_date"].nunique()) if not cal_df.empty else 0, "by_region": []})
    for mm, val in bl_map.items():
        if mm < cal_cur_month:
            merged_months[mm] = val
    for mm, val in live_map.items():
        if mm < cal_cur_month and mm not in merged_months:
            merged_months[mm] = val
    monthly_summary = [merged_months[k] for k in sorted(merged_months.keys(), reverse=True)[:5]]

    prev_regs = []
    for r, rg in p_df.groupby("region_short"):
        rk = kpi_of(rg)
        prev_regs.append({"region": str(r), "sales": rk["sales"], "orders": rk["orders"]})
    prev_regs.sort(key=lambda x: -x["sales"])

    month_stats = kpi_of(m_df)
    active_days_cnt = len(daily)
    day_avg_val = round(month_stats['sales'] / active_days_cnt, 2) if active_days_cnt else 0.0
    avg_order_val = int(round(month_stats['sales'] / month_stats['orders'])) if month_stats['orders'] else 0
    pm_first = (dt.date.fromisoformat(latest_day[:7] + '-01') - dt.timedelta(days=1)).strftime('%Y-%m')
    prev_month_kpi_val = kpi_of(f[f['attr_month'] == pm_first])
    for rec in load_baseline(vkey):
        if str(rec.get('month', ''))[:7] == pm_first:
            ps = round(float(rec.get('sales') or 0), 2)
            pp = round(float(rec.get('profit') or 0), 2)
            prev_month_kpi_val = {'sales': ps, 'profit': pp, 'cost': round(ps - pp, 2), 'margin': round(pp / ps * 100, 2) if ps > 0 else 0.0, 'orders': int(rec.get('orders') or 0), 'stores': int(rec.get('stores') or 0), 'items': int(rec.get('items') or 0)}
            break
    day_stores_list = rank_df(d_df, 'store', 1000)
    prev_day_stores_list = rank_df(p_df, 'store', 1000)
    prev_month_cur = (dt.date.fromisoformat(cur_month + '-01') - dt.timedelta(days=1)).strftime('%Y-%m')
    prev_d_df = f[f['attr_month'] == prev_month_cur]
    prev_daily = []
    for pd_day, pg in prev_d_df.groupby('attr_date'):
        pkd = kpi_of(pg)
        prev_daily.append({'date': str(pd_day), 'day': str(pd_day)[5:], 'sales': pkd['sales'], 'profit': pkd['profit'], 'orders': pkd['orders'], 'stores': pkd['stores'], 'margin': pkd['margin']})
    prev_daily.sort(key=lambda x: x['date'])
    prev_store_rank = rank_df(prev_d_df, 'store', 20)
    prev_cat_rank = []
    for pc_name, pc_g in prev_d_df.groupby('category_first'):
        pc_k = kpi_of(pc_g)
        prev_cat_rank.append({'cat': str(pc_name), 'sales': pc_k['sales']})
    prev_cat_rank.sort(key=lambda x: -x['sales'])
    prev_region_list = []
    for pr_reg, pr_g in p_df.groupby('region_short'):
        pr_k = kpi_of(pr_g)
        prev_region_list.append({'region': str(pr_reg), 'sales': pr_k['sales'], 'profit': pr_k['profit'], 'orders': pr_k['orders'], 'stores': pr_k['stores']})
    prev_region_list.sort(key=lambda x: -x['sales'])
    return {
        "label": label,
        "latest_day": latest_day,
        "cur_month": cur_month,
        "display_month": cur_month,
        "cal_cur_month": cal_cur_month,
        "day_kpi": kpi_of(d_df),
        "month_kpi": kpi_of(m_df),
        "cal_month_kpi": cal_month_kpi,
        "prev_day": prev_day,
        "prev_day_kpi": kpi_of(p_df),
        "prev_day_regions": prev_regs,
        "by_region_day": by_region_day,
        "by_region_month": by_region_month,
        "trend": trend,
        "daily": daily,
        "store_rank_day": store_rank_day,
        "store_rank": store_rank,
        "cat_rank": cat_rank,
        "goods_rank": goods_rank,
        "monthly_summary": monthly_summary,
        "day_stores": day_stores_list,
        "prev_day_stores": prev_day_stores_list,
        "prev_month": pm_first,
        "prev_month_store_rank": prev_store_rank,
        "prev_month_cat_rank": prev_cat_rank,
        "prev_month_daily": prev_daily,
        "by_region_prevday": prev_region_list,
        "prev_month_kpi": prev_month_kpi_val,
        "active_days": active_days_cnt,
        "day_avg": day_avg_val,
        "avg_order": avg_order_val,
    }


def get_cal_cur_month():
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).strftime("%Y-%m")


def main():
    t0 = time.time()
    rows = fetch_pool()
    f = prepare_frame(rows)
    bj_today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).strftime("%Y-%m-%d")
    valid_days = sorted(set(str(d) for d in f["attr_date"].dropna().unique().tolist() if str(d) <= bj_today), reverse=True)
    pool_latest_day = valid_days[0] if valid_days else bj_today
    prev_pool_days = [d for d in valid_days if d < pool_latest_day]
    pool_prev_day = prev_pool_days[0] if prev_pool_days else pool_latest_day

    views = {}
    for vk, vlabel, pred in VIEWS:
        fv = pred(f)
        views[vk] = build_view(fv, vlabel, pool_latest_day, vk, get_cal_cur_month(), pool_prev_day=pool_prev_day, today_iso=bj_today)
        vdays = [str(d) for d in fv["attr_date"].dropna().unique().tolist() if str(d) < pool_latest_day and str(d) <= bj_today]
        last_active = max(vdays) if vdays else ""
        views[vk]["view_last_active_day"] = last_active
        if last_active and last_active != pool_prev_day:
            views[vk]["last_active_stores"] = views[vk].get("prev_day_stores", [])
            sub_la = fv[fv["attr_date"] == last_active]
            la_rows = []
            for st_name, sg in sub_la.groupby("store"):
                sk = kpi_of(sg)
                la_rows.append({"store": str(st_name), "sales": sk["sales"], "profit": sk["profit"], "orders": sk["orders"], "margin": sk["margin"], "region": str(sg["region_short"].iloc[0])})
            la_rows.sort(key=lambda x: -x["sales"])
            views[vk]["last_active_stores"] = la_rows

    all_v = views["all"]
    now_bj = (dt.datetime.utcnow() + dt.timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")
    data = {
        "generated_at": now_bj,
        "source": "multi_pc_shared_pool",
        "pool_items": len(rows),
        "clean_items": int(len(f)),
        "views": views,
    }
    for k, v in all_v.items():
        data[k] = v

    (ROOT / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    meta = {
        "generated_at": now_bj,
        "elapsed_sec": round(time.time() - t0, 2),
        "pool_items": len(rows),
        "clean_items": int(len(f)),
        "latest_day": all_v["latest_day"],
        "cur_month": all_v["cur_month"],
        "month_sales": all_v["month_kpi"]["sales"],
        "prev_month_sales": all_v["prev_month_kpi"]["sales"],
    }
    (ROOT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    seed_ok = inject_seed(data, ROOT)
    meta["seed_injected"] = seed_ok
    print("BUILD OK", json.dumps(meta, ensure_ascii=False))


def clean_boss_html(html_txt):
    html_txt = re.sub(r"\n?\s*<div class=\"sub\">[^<]*<i></i>[^<]*</div>", "", html_txt)
    html_txt = re.sub(r"\n?\s*<div class=\"src-note\">\u5408\u5e76\u6e90[^<]*</div>", "", html_txt)
    html_txt = html_txt.replace('<span class="tag tag-pm">\u603b\u76d8\u7559\u5b58</span>', "")
    html_txt = re.sub(r"\n?\s*<div class=\"mp-note\">\u53e3\u5f84[^<]*</div>", "", html_txt)
    html_txt = re.sub(r"\n?\s*<!--[^>]*\u4e1c\u54e5[^>]*-->", "", html_txt)
    html_txt = re.sub(
        r'(<div class="footer">).*?(</div>)',
        lambda m: m.group(1) + "\n        \u6570\u636e\u6bcf 5 \u5206\u949f\u66f4\u65b0 \u00b7 \u672c\u9875\u6bcf\u5206\u949f\u81ea\u52a8\u5237\u65b0\n      " + m.group(2),
        html_txt, flags=re.S,
    )
    html_txt = html_txt.replace("'\u53e3\u5f84\u4e0e\u96ef\u52a9\u624b\u4e00\u81f4 \u00b7 \u5171 <b>'", "'\u5171 <b>'")
    return html_txt


def inject_seed(data_obj, root_dir):
    idx_file = root_dir / 'index.html'
    if not idx_file.is_file():
        return False
    html_txt = idx_file.read_text(encoding='utf-8')
    pat = re.compile(r'(<script id="seed-data" type="application/json">).*?(</script>)', re.S)
    if not pat.search(html_txt):
        return False
    js = json.dumps(data_obj, ensure_ascii=False, separators=(',', ':')).replace('</', '<' + '\\/')
    html_txt = pat.sub(lambda m: m.group(1) + js + m.group(2), html_txt, count=1)
    html_txt = clean_boss_html(html_txt)
    idx_file.write_text(html_txt, encoding='utf-8')
    return True


if __name__ == "__main__":
    main()
