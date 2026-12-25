import io
from pathlib import Path
import pandas as pd
import streamlit as st

KEYS = ["Регион", "Тип", "Лот", "Площадь", "Цена"]


def rank(source):
    raw = pd.read_excel(source, engine="openpyxl")
    if set(KEYS) - set(raw):
        raise ValueError
    data = raw[KEYS].copy()
    for col in KEYS[:3]:
        data[col] = data[col].astype("string").str.strip().replace("", pd.NA)
    for col in KEYS[3:]:
        s = data[col].astype(str).str.replace(r"[\s₽]", "", regex=True).str.replace(",", ".")
        n = pd.to_numeric(s, errors="coerce")
        data[col] = n.where((n > 0) & (n < float("inf")))
    data = data.dropna().drop_duplicates().copy()
    data["₽/м²"] = data.Цена / data.Площадь
    data["Место"] = data.groupby(KEYS[:2])["₽/м²"].rank(method="min").astype(int)
    return data.sort_values(["Регион", "Тип", "₽/м²"]), len(raw)-len(data)


def export(data):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        data.to_excel(writer, index=False, sheet_name="Рейтинг")
        ws = writer.sheets["Рейтинг"]
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 26
            for cell in col:
                if cell.data_type == "f":
                    cell.data_type = "s"
    return buf.getvalue()


def main():
    st.set_page_config(page_title="EstateRadar", layout="wide")
    st.markdown("""<div style="background:#103748;padding:24px 32px;border-radius:16px;color:white">
    <span style="color:#76e2c6;letter-spacing:3px">◈ ESTATERADAR</span>
    <div style="font-size:30px;font-weight:650">Недвижимость на торгах</div>
    Сравнение предложений по цене квадратного метра</div>""", unsafe_allow_html=True)
    file = st.file_uploader("Загрузите Excel или изучите пример ниже", type="xlsx")
    demo = Path(__file__).with_name("demo.xlsx")
    with st.expander("Формат таблицы и шаблон"):
        st.write("Первый лист • Регион, Тип, Лот, Площадь (м²), Цена (₽). Заголовки без единиц измерения.")
        st.download_button("Скачать шаблон", demo.read_bytes(), "demo.xlsx")
    try:
        data, skipped = rank(file or demo)
    except Exception:
        st.error("Проверьте файл XLSX и названия столбцов в шаблоне.")
        return
    if skipped:
        st.warning(f"Пропущено строк с ошибками и точных дублей — {skipped}")
    if data.empty:
        st.warning("Нет корректных строк.")
        return
    if not file:
        st.caption("ДЕМО   /   Все объекты вымышлены")
    a,b,c = st.columns(3)
    for box, col in zip((a,b), KEYS[:2]):
        choice = box.selectbox(col, [None, *sorted(data[col].unique())], format_func=lambda x: x or "Все")
        if choice:
            data = data[data[col] == choice]
    budget = c.number_input("Бюджет, ₽ · 0 без ограничения", min_value=0, step=100000)
    if budget:
        data = data[data.Цена <= budget]
    if data.empty:
        st.info("Увеличьте бюджет или измените фильтры.")
        return
    a,b,c = st.columns(3)
    a.metric("Предложений", len(data))
    b.metric("Минимальная цена", f"{data.Цена.min():,.0f} ₽".replace(",", " "))
    c.metric("Медиана за м²", f"{data['₽/м²'].median():,.0f} ₽".replace(",", " "))
    st.subheader("Рейтинг лотов")
    st.caption("Место внутри региона и типа до фильтра по бюджету. Чем дешевле м², тем выше позиция.")
    st.dataframe(data, hide_index=True, width="stretch", column_config={
        "₽/м²": st.column_config.NumberColumn(format="%.2f"),
        "Площадь": "Площадь, м²", "Цена": "Цена, ₽"})
    st.download_button("Скачать рейтинг Excel", export(data), "rating.xlsx", type="primary")


if __name__ == "__main__":
    main()
