import streamlit as st
import pandas as pd
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph

# ---------------- CONFIG ----------------
st.set_page_config("Question Paper Generator", "📄", "wide")
st.title("📄 Smart Question Paper Generator")

styles = getSampleStyleSheet()

# ---------------- PAPER DETAILS ----------------
st.markdown("## 📝 Paper Details")
title = st.text_input("Question Paper Title *")
time = st.text_input("Time Duration *")
instructions = st.text_area("Instructions (Optional)")

# ---------------- MODE ----------------
st.markdown("## ⚙️ Arrangement Mode")
mode = st.radio(
    "Select Mode",
    ["All Questions Together", "Unit / Section Wise"]
)

global_total_marks = None
if mode == "All Questions Together":
    global_total_marks = st.number_input(
        "Total Marks *",
        min_value=1,
        step=1
    )

# ---------------- CSV UPLOAD ----------------
uploaded_file = st.file_uploader("Upload Question Bank CSV", type=["csv"])

def parse_csv(file):
    df = pd.read_csv(file)
    if not {"Unit", "Question"}.issubset(df.columns):
        st.error("CSV must contain Unit and Question columns")
        return pd.DataFrame()
    df.fillna("", inplace=True)
    return df

# ---------------- UTILITIES ----------------
def distribute_marks(total, questions):
    n = len(questions)
    if n == 0:
        return
    base = total // n
    rem = total % n
    for i, q in enumerate(questions):
        q["Marks"] = base + (1 if i < rem else 0)

def draw_paragraph(c, text, x, y, width):
    p = Paragraph(text, styles["Normal"])
    w, h = p.wrap(width, 1000)
    p.drawOn(c, x, y - h)
    return h

# ---------------- PDF GENERATION ----------------
def generate_pdf(sections, total_marks):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    left = 50
    right = width - 50
    top = height - 50
    bottom = 80
    text_width = right - left

    y = top

    # ---------- HEADER ----------
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width / 2, y, title)
    y -= 25

    c.setFont("Helvetica", 11)
    c.drawString(left, y, f"Time: {time}")
    c.drawRightString(right, y, f"Total Marks: {total_marks}")
    y -= 20

    if instructions:
        c.drawString(left, y, "Instructions:")
        y -= 15
        for line in instructions.split("\n"):
            c.drawString(left + 15, y, line)
            y -= 14
        y -= 10

    qno = 1

    for sec in sections:
        if not sec["Questions"]:
            continue

        # Section marks calculation
        if sec["AnswerAny"] > 0:
            sec_marks = sec["AnswerAny"] * sec["Questions"][0]["Marks"]
            header = f"{sec['Name']} (Answer ANY {sec['AnswerAny']})"
        else:
            sec_marks = sum(q["Marks"] for q in sec["Questions"])
            header = sec["Name"]

        # ---------- SPACE BEFORE NEW SECTION ----------
        y -= 20
        if y < bottom + 60:
            c.showPage()
            y = top

        # ---------- DRAW SECTION HEADER ----------
        c.setFont("Helvetica-Bold", 13)
        c.drawString(left, y, header)
        c.drawRightString(right, y, f"{sec_marks} Marks")
        y -= 25
        c.setFont("Helvetica", 11)

        # ---------- DRAW QUESTIONS ----------
        for q in sec["Questions"]:
            q_text = f"<b>Q{qno}.</b> {q['Text']} <i>({q['Marks']} Marks)</i>"
            p = Paragraph(q_text, styles["Normal"])
            _, q_height = p.wrap(text_width, 1000)

            opt_height = len(q["Options"]) * 15
            required = q_height + opt_height + 25

            if y - required < bottom:
                c.showPage()
                y = top

                # Repeat header on new page
                c.setFont("Helvetica-Bold", 13)
                c.drawString(left, y, header)
                c.drawRightString(right, y, f"{sec_marks} Marks")
                y -= 25
                c.setFont("Helvetica", 11)

            used = draw_paragraph(c, q_text, left, y, text_width)
            y -= used + 6

            for opt in q["Options"]:
                used = draw_paragraph(c, opt, left + 20, y, text_width - 20)
                y -= used + 3

            y -= 8
            qno += 1

    c.save()
    return buf.getvalue()

# ---------------- MAIN APP ----------------
if uploaded_file:
    df = parse_csv(uploaded_file)

    if not df.empty:
        st.success("✅ CSV Loaded Successfully")

        sections = []

        # ---------- SECTIONS ----------
        if mode == "Unit / Section Wise":
            st.markdown("## 📚 Sections")
            sec_count = st.number_input("Number of Sections", 1, 10, 1)

            for i in range(sec_count):
                st.markdown(f"### Section {chr(65+i)}")
                sections.append({
                    "Name": st.text_input("Section Name", f"Section {chr(65+i)}", key=f"name{i}"),
                    "Total": st.number_input("Section Total Marks", min_value=1, key=f"tm{i}"),
                    "AnswerAny": st.number_input("Answer ANY (0 = compulsory)", 0, key=f"attempt{i}"),
                    "Questions": []
                })
        else:
            sections.append({
                "Name": "Questions",
                "Total": global_total_marks,
                "AnswerAny": 0,
                "Questions": []
            })

        # ---------- QUESTION SELECTION ----------
        st.markdown("## 🧾 Question Selection")

        for idx, row in df.iterrows():
            cols = st.columns([0.05, 0.6, 0.25])

            include = cols[0].checkbox("", key=f"inc{idx}")

            options = []
            for opt in ["OptionA", "OptionB", "OptionC", "OptionD"]:
                if opt in df.columns and row[opt]:
                    options.append(f"{chr(65+len(options))}. {row[opt]}")

            display = row["Question"]
            if options:
                display += "\n" + "\n".join(options)

            cols[1].markdown(display)

            sec_idx = 0
            if mode == "Unit / Section Wise":
                sec_idx = cols[2].selectbox(
                    "Section",
                    range(len(sections)),
                    format_func=lambda x: sections[x]["Name"],
                    key=f"sec{idx}"
                )

            if include:
                sections[sec_idx]["Questions"].append({
                    "Text": row["Question"],
                    "Options": options,
                    "Marks": 0
                })

        # ---------- PREVIEW ----------
        if st.button("👀 Preview Question Paper"):
            valid = [s for s in sections if s["Questions"]]

            if not title or not time:
                st.error("❌ Title and Time are required")
            elif not valid:
                st.error("❌ No questions selected")
            else:
                for s in valid:
                    distribute_marks(s["Total"], s["Questions"])

                st.markdown("## 📘 Preview")
                for s in valid:
                    st.markdown(f"### {s['Name']}")
                    for i, q in enumerate(s["Questions"], 1):
                        st.write(f"Q{i}. {q['Text']} ({q['Marks']} Marks)")

                # Sum of all section marks
                total_marks = sum(s["Total"] for s in valid)

                pdf = generate_pdf(valid, total_marks=total_marks)

                st.download_button(
                    "📥 Download Question Paper PDF",
                    pdf,
                    "Question_Paper.pdf",
                    "application/pdf"
                )
else:
    st.info("Upload CSV to start")
