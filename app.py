import io
import json
import time

import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

MODEL = "gemini-3.5-flash-lite"
MIME = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}

st.set_page_config(page_title="Читалка документов", page_icon="📄")
st.title("Читалка документов")

password = st.text_input("Пароль", type="password")
if password != st.secrets["APP_PASSWORD"]:
    if password:
        st.error("Неверный пароль")
    st.stop()


def read(client, file, names):
    mime = MIME[file.name.rsplit(".", 1)[-1].lower()]
    prompt = (f"Верни один JSON-объект с ключами {json.dumps(names, ensure_ascii=False)}. "
              "Значения строками. Чего нет в документе, оставь пустым, не выдумывай.")
    for attempt in range(3):
        try:
            answer = client.models.generate_content(
                model=MODEL,
                contents=[types.Part.from_bytes(data=file.getvalue(), mime_type=mime), prompt],
                config={"response_mime_type": "application/json"},
            )
            data = json.loads(answer.text)
            return {n: str(data.get(n) or "") for n in names}
        except Exception:
            if attempt == 2:
                raise
            time.sleep(10)


files = st.file_uploader("PDF или фото", type=list(MIME), accept_multiple_files=True)
fields = st.text_input("Что искать (через запятую)", "номер, дата, продукт, марка, производитель")

if st.button("Прочитать документы", type="primary"):
    names = list(dict.fromkeys(x.strip() for x in fields.split(",") if x.strip()))
    if not files or not names:
        st.warning("Добавьте файлы и напишите, что искать")
        st.stop()

    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    bar = st.progress(0.0)
    rows = []
    for i, file in enumerate(files, 1):
        row = {"Файл": file.name}
        try:
            row.update(read(client, file, names))
            row["Ошибка"] = ""
        except Exception as e:
            print(file.name, e)  # подробности видны только вам в логах
            row["Ошибка"] = "Не удалось прочитать, попробуйте позже"
        rows.append(row)
        bar.progress(i / len(files))
    st.session_state.table = pd.DataFrame(rows)

if "table" in st.session_state:
    table = st.session_state.table
    st.dataframe(table, hide_index=True)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        table.to_excel(writer, index=False)
        for row in writer.sheets["Sheet1"].iter_rows():
            for cell in row:
                if cell.data_type == "f":  # текст из документа не должен стать формулой
                    cell.data_type = "s"
    st.download_button("Скачать Excel", buffer.getvalue(), "result.xlsx")
