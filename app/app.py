"""metrix · куда поставить товар — веб-приложение для ТП и супервайзера.

Показывает готовые результаты решения (ноутбуки 01–03): план на месяц, категории точек,
прогноз для любой пары «точка × товар». Модель здесь не обучается — данные лежат в data/.
Запуск локально:  streamlit run app.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

HERE = Path(__file__).parent
DATA = HERE / "data"
st.set_page_config(page_title="metrix · куда поставить товар", page_icon="📦", layout="wide")

CAT_NAMES = {"A": "A — сильные", "B": "B — выше среднего", "C": "C — средние",
             "D": "D — ниже среднего", "E": "E — слабые", "KA": "KA — сети"}
ACTION_NAMES = {"current": "уже берут", "new": "новая постановка", "do_not_sell": "не продавать"}


@st.cache_data(show_spinner="Загружаю данные…")
def load():
    outlets = pd.read_csv(DATA / "outlets.csv")
    skus = pd.read_csv(DATA / "skus.csv")
    reps = pd.read_csv(DATA / "reps.csv")
    pairs = pd.read_csv(DATA / "pairs.csv.gz")
    plan = pd.read_csv(DATA / "plan.csv.gz")
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    plan = (plan.merge(skus[["sku_id", "name", "group"]], on="sku_id")
                .merge(outlets[["outlet_id", "type", "district", "locality"]], on="outlet_id"))
    return outlets, skus, reps, pairs, plan, meta


outlets, skus, reps, pairs, plan, meta = load()
rep_label = {r.rep_id: f"{r.rep_name} ({r.rep_id})" for r in reps.itertuples()}
sku_label = {s.sku_id: f"{s.name} ({s.sku_id})" for s in skus.itertuples()}


def money(x):
    return f"{x:,.0f} ₸".replace(",", " ")


def plan_table(df, cols):
    out = df[cols].rename(columns={"outlet_id": "точка", "type": "тип", "name": "товар", "units": "шт/мес",
                                   "amount_kzt": "₸/мес", "kg": "кг", "reason": "почему", "group": "группа",
                                   "rep_name": "ТП", "district": "район"})
    return out


st.title("📦 metrix · куда поставить товар")
st.caption("Прототип для хакатона XCELERATE. Данные синтетические. Прогноз — продажи на 2–3-й месяц после постановки.")

tab_rep, tab_sv, tab_sku, tab_pair, tab_about = st.tabs(
    ["🧑‍💼 План ТП", "👥 Супервайзер", "🏷️ Товар и категории", "🔎 Прогноз для пары", "ℹ️ О решении"])

# ---------------- План ТП ----------------
with tab_rep:
    rep_id = st.selectbox("Торговый представитель", reps.rep_id, format_func=rep_label.get, key="rep")
    p = plan[plan.rep_id == rep_id]
    cur, new, dns = p[p.action == "current"], p[p.action == "new"], p[p.action == "do_not_sell"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Точек у ТП", int((outlets.rep_id == rep_id).sum()))
    c2.metric("Уже берут, в месяц", money(cur.amount_kzt.sum()), f"{cur.units.sum():,.0f} шт".replace(",", " "), delta_color="off")
    c3.metric("Новые постановки", money(new.amount_kzt.sum()), f"+{len(new)} постановок", delta_color="normal")
    c4.metric("«Не продавать»", f"{len(dns)} строк")

    st.subheader(f"✅ Поставить в следующем месяце ({len(new)} из 15)")
    st.dataframe(plan_table(new.sort_values("amount_kzt", ascending=False),
                            ["outlet_id", "type", "name", "units", "amount_kzt", "kg", "reason"]),
                 hide_index=True, width="stretch")

    st.subheader("⛔ Сюда не продавать")
    kind = np.where(dns.reason.str.startswith("Завезли"), "товар без движения", "не ставить")
    f = st.radio("Показать", ["все", "товар без движения", "не ставить"], horizontal=True, key="dnsf")
    d = dns if f == "все" else dns[kind == f]
    st.dataframe(plan_table(d, ["outlet_id", "type", "name", "reason"]), hide_index=True, width="stretch", height=300)

    with st.expander(f"📋 Что точки уже берут ({len(cur)} пар)"):
        by_outlet = (cur.groupby(["outlet_id", "type"]).agg(товаров=("sku_id", "size"), шт=("units", "sum"),
                     тенге=("amount_kzt", "sum")).sort_values("тенге", ascending=False).reset_index())
        st.dataframe(by_outlet.rename(columns={"outlet_id": "точка", "type": "тип"}), hide_index=True, width="stretch")

    st.download_button("⬇️ Скачать план ТП (CSV)", p.drop(columns=["group", "locality"]).to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"plan_{rep_id}.csv", mime="text/csv")

# ---------------- Супервайзер ----------------
with tab_sv:
    sv_id = st.selectbox("Супервайзер", sorted(reps.supervisor_id.unique()), key="sv")
    sv = plan.merge(reps, on="rep_id")
    sv = sv[sv.supervisor_id == sv_id]
    c1, c2, c3 = st.columns(3)
    c1.metric("Уже берут, в месяц", money(sv[sv.action == "current"].amount_kzt.sum()))
    c2.metric("Новые постановки, в месяц", money(sv[sv.action == "new"].amount_kzt.sum()))
    c3.metric("Строк «не продавать»", int((sv.action == "do_not_sell").sum()))

    t = sv.pivot_table(index="rep_name", columns="action", values="amount_kzt", aggfunc="sum").fillna(0)
    t["строк «не продавать»"] = sv[sv.action == "do_not_sell"].groupby("rep_name").size()
    t = t.rename(columns={"current": "уже берут, ₸", "new": "новые, ₸"})[["уже берут, ₸", "новые, ₸", "строк «не продавать»"]]
    st.subheader("По торговым представителям")
    st.dataframe(t.sort_values("новые, ₸", ascending=False).style.format("{:,.0f}"), width="stretch")
    st.bar_chart(t[["новые, ₸"]], horizontal=True, height=260)

    left, right = st.columns(2)
    with left:
        st.subheader("🏆 Главные постановки")
        st.dataframe(plan_table(sv[sv.action == "new"].sort_values("amount_kzt", ascending=False).head(10),
                                ["rep_name", "outlet_id", "type", "name", "units", "amount_kzt"]), hide_index=True, width="stretch")
    with right:
        st.subheader("⚠️ Главные риски: товар без движения")
        dead = sv[(sv.action == "do_not_sell") & sv.reason.str.startswith("Завезли")]
        risk = dead.groupby("name").size().sort_values(ascending=False).head(10).rename("пар без движения").reset_index()
        st.dataframe(risk.rename(columns={"name": "товар"}), hide_index=True, width="stretch")

# ---------------- Товар и категории ----------------
with tab_sku:
    sku_id = st.selectbox("Товар", skus.sku_id, format_func=sku_label.get, key="sku",
                          index=int(np.flatnonzero(skus.sku_id == "S19")[0]) if "S19" in set(skus.sku_id) else 0)
    s = skus.set_index("sku_id").loc[sku_id]
    st.caption(f"Группа: {s.group} · цена {money(s.price_kzt)} · минимальная партия {s.min_pack} шт · вес {s.weight_kg} кг")
    e = pairs[pairs.sku_id == sku_id].merge(outlets, on="outlet_id")
    port = e.groupby("category").agg(
        точек=("outlet_id", "size"),
        **{"шт/мес от": ("potential", "min"), "медиана": ("potential", "median"), "до": ("potential", "max")},
        **{"товар уже стоит": ("stocked", "mean")},
        **{"главный тип": ("type", lambda x: x.value_counts().index[0])},
        **{"площадь, м²": ("area_m2", "median")})
    port.index = [CAT_NAMES.get(i, i) for i in port.index]
    st.subheader("Портрет категорий")
    st.dataframe(port.style.format({"шт/мес от": "{:.1f}", "медиана": "{:.1f}", "до": "{:.0f}",
                                    "товар уже стоит": "{:.0%}", "площадь, м²": "{:.0f}"}), width="stretch")
    st.subheader("Из каких типов точек состоит каждая категория")
    mix = pd.crosstab(e.category.map(CAT_NAMES), e.type, normalize="index")
    st.bar_chart(mix, horizontal=True, stack="normalize", height=300)
    st.info("Категория — по потенциалу точки именно для этого товара. Одна и та же точка может быть «A» для энергетика и «E» для корма.")

# ---------------- Прогноз для пары ----------------
with tab_pair:
    c1, c2 = st.columns(2)
    o_id = c1.selectbox("Точка", outlets.outlet_id, key="po",
                        format_func=lambda i: f"{i} · {outlets.set_index('outlet_id').at[i, 'type']}")
    s_id = c2.selectbox("Товар", skus.sku_id, format_func=sku_label.get, key="ps")
    r = pairs[(pairs.outlet_id == o_id) & (pairs.sku_id == s_id)].iloc[0]
    o = outlets.set_index("outlet_id").loc[o_id]; s = skus.set_index("sku_id").loc[s_id]
    st.caption(f"{o.type} · район {o.district} · {o.locality} · площадь {o.area_m2 if pd.notna(o.area_m2) else '—'} м² · ТП {rep_label[o.rep_id]}"
               + (" · новая точка" if pd.notna(o.opened_at) else ""))
    a, b, c = st.columns(3)
    a.metric("Категория точки для товара", CAT_NAMES[r.category])
    if r.stocked:
        b.metric("Товар уже стоит: темп, шт/мес", f"{r.potential:.1f}")
        c.metric("В деньгах, в месяц", money(r.potential * s.price_kzt * meta["discount"]))
        st.success("Товар уже стоит в этой точке — прогноз не нужен, показан фактический темп (с поправкой на сезон янв–фев).")
    else:
        b.metric("Прогноз, шт/мес", f"{r.pred:.1f}", f"похожие точки: {r.rate_sku_type:.0f}", delta_color="off")
        c.metric("Риск не продать партию за 2 мес", f"{r.p_fail:.0%}")
        if r.p_fail >= 0.9:
            st.error(f"Не ставить: партия {s.min_pack} шт почти наверняка не продастся за 2 месяца — заморозим {money(s.min_pack * s.price_kzt * meta['discount'])}.")
        elif r.p_fail >= 0.5:
            st.warning("Рискованно: шанс продать партию за 2 месяца ниже 50%.")
        else:
            st.success(f"Можно ставить: ожидаемо ~{money(r.pred * s.price_kzt * meta['discount'])} в месяц.")
        st.caption("Новые постановки продают в среднем вдвое меньше, чем похожие точки, где товар уже стоит (перекос выбора) — модель это учитывает.")

# ---------------- О решении ----------------
with tab_about:
    st.subheader("Как это работает")
    st.markdown("""
1. **Очистка отгрузок.** Цена за штуку (сумма / штуки) выдаёт ошибки в количестве: ×10, 0 шт, 1–2 шт. 5 670 строк восстановлены по сумме, 2 854 дубля удалены.
2. **Модель.** Ансамбль Ridge + RandomForest на `log1p(штук)`, обучен на 2 000 реальных новых постановках (`val_pairs`).
3. **Категории.** По каждому товару 5 групп по потенциалу (A–E) и отдельно сети (KA).
4. **«Не продавать».** Завезли один раз и 8+ недель нет повтора; либо модель на 90%+ уверена, что партия не продастся за 2 месяца.
5. **Новые постановки.** До 15 на ТП, по ожидаемой выгоде в тенге за вычетом риска заморозить партию.
""")
    q = pd.DataFrame({"Способ": ["Стартовое решение", "Стартовое × поправка на перекос", "Линейная регрессия", "Ансамбль Ridge + RF"],
                      "Ошибка в разах (CV)": [2.18, 1.83, 1.69, 1.67]})
    st.subheader("Точность прогноза")
    st.bar_chart(q.set_index("Способ"), horizontal=True, height=220)
    st.markdown("""
**Где идея «похожие точки продают похоже» работает хуже всего:** корма для животных (ошибка ×1,92 против ×1,53 у импульсных товаров):
корм покупают владельцы животных, а их не видно по другим отгрузкам. **Новые точки** прогнозируются так же хорошо, как старые (×1,68 / ×1,67).
""")
