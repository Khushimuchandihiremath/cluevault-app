import sqlite3
from datetime import date
import streamlit as st

st.set_page_config(page_title="ClueVault", page_icon="🔍", layout="wide")
DB_PATH = "community_lost_found.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_type TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                area TEXT NOT NULL,
                item_date TEXT NOT NULL,
                public_desc TEXT NOT NULL,
                secret_clue TEXT NOT NULL,
                contact_info TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Reported'
            )
            """
        )


def score_match(a, b):
    score = 40 if a["category"] == b["category"] else 0
    area_a = a["area"].strip().lower()
    area_b = b["area"].strip().lower()
    if area_a in area_b or area_b in area_a:
        score += 30
    wa = {w.lower() for w in (a["title"] + " " + a["public_desc"]).split() if len(w) > 2}
    wb = {w.lower() for w in (b["title"] + " " + b["public_desc"]).split() if len(w) > 2}
    return score + min(len(wa & wb) * 10, 30)


init_db()
st.title("🔍 ClueVault")
st.caption("Local-only • Privacy-first • Smart matching with hidden ownership clues")

tab1, tab2, tab3 = st.tabs(
    ["1. Report Lost / Found", "2. Browse & Smart Matches", "3. Verify Claim & Status"]
)

with tab1:
    with st.form("report_form", clear_on_submit=True):
        rtype = st.selectbox("Type", ["Lost", "Found"])
        title = st.text_input("Item Name")
        cat = st.selectbox(
            "Category",
            ["Electronics", "Wallet / ID", "Keys", "Bag / Luggage", "Documents", "Pet", "Jewelry / Watch", "Other"],
        )
        area = st.text_input("Neighborhood / Public Place")
        idate = st.date_input("Date", value=date.today())
        desc = st.text_area("Public Description (keep secret marks out)")
        clue = st.text_input("Private Verification Clue", type="password")
        contact = st.text_input("Private Contact (hidden until verified)", type="password")
        if st.form_submit_button("Save Report Securely"):
            if all([title, area, desc, clue, contact]):
                with get_conn() as conn:
                    conn.execute(
                        """
                        INSERT INTO items (report_type, title, category, area, item_date, public_desc, secret_clue, contact_info)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (rtype, title.strip(), cat, area.strip(), str(idate), desc.strip(), clue.strip(), contact.strip()),
                    )
                st.success("Saved locally! Your contact stays hidden until verified.")
            else:
                st.error("Please fill in every box.")

with tab2:
    with get_conn() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()]
    if not rows:
        st.info("No items reported yet.")
    for item in rows:
        opp = "Found" if item["report_type"] == "Lost" else "Lost"
        matches = sorted(
            [(score_match(item, other), other) for other in rows if other["report_type"] == opp and other["status"] != "Returned" and score_match(item, other) >= 40],
            key=lambda x: x[0],
            reverse=True,
        )
        with st.container(border=True):
            st.markdown(f"### [{item['report_type']}] #{item['id']}: {item['title']} — `{item['status']}`")
            st.write(f"**{item['category']}** | {item['area']} | {item['item_date']} — {item['public_desc']}")
            st.caption("🔒 Contact and clue stay private.")
            if matches:
                with st.expander(f"✨ {len(matches)} Smart Match(es)"):
                    for sc, m in matches[:3]:
                            st.write(f"-**{sc}%** match: #{m['title']} ({m['area']})")

with tab3:
    st.subheader("Verify Claim and Update Status")
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    if not rows:
        st.info("No reports available yet.")
    else:
        items = [dict(r) for r in rows]
        opts = {f"#{it['id']} [{it['report_type']}] {it['title']} ({it['status']})".strip(): it for it in items}
        sel_label = st.selectbox("Select a report", list(opts.keys()))
        sel = opts[sel_label]
        st.write(f"**Category:** {sel['category']} | **Area:** {sel['area']} | **Date:** {sel['item_date']}")
        st.write(f"**Public Description:** {sel['public_desc']}")
        clue_guess = st.text_input("Enter Private Verification Clue to reveal contact", type="password")
        if st.button("Verify Clue"):
            if clue_guess.strip().lower() == (sel["secret_clue"] or "").strip().lower():
                st.success(f"Verified! Contact Info: {sel['contact_info']}")
            else:
                st.error("Clue does not match.")
        statuses = ["Reported", "Claimed", "Returned"]
        idx = statuses.index(sel["status"]) if sel["status"] in statuses else 0
        new_status = st.selectbox("Update Status", statuses, index=idx)
        if st.button("Save Status"):
            with get_conn() as conn:
                conn.execute("UPDATE items SET status = ? WHERE id = ?", (new_status, sel["id"]))
            st.success(f"Status updated to {new_status}.")
