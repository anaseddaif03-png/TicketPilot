# -*- coding: utf-8 -*-
"""
TICKETPILOT — INTERFACE WEB
Multi-clients : CLIENT_A · CLIENT_B · CLIENT_C
"""

import os
import datetime
import xml.etree.ElementTree as ET
import base64
import re

import streamlit as st
from fpdf import FPDF
from dotenv import load_dotenv

load_dotenv()

# ══════════════════════════════════════════════════════════════
# LAZY IMPORTS
# ══════════════════════════════════════════════════════════════
def get_rag():
    from rag import analyser_ticket, build_vectorstore, rebuild_client
    return analyser_ticket, build_vectorstore, rebuild_client

def get_db():
    from database import (
        sauvegarder_ticket, get_tous_tickets,
        sauvegarder_message, get_statistiques
    )
    return sauvegarder_ticket, get_tous_tickets, sauvegarder_message, get_statistiques

def get_mistral_client():
    from mistralai import Mistral
    return Mistral(api_key=os.getenv("MISTRAL_API_KEY"))

def get_plotly():
    import plotly.graph_objects as go
    return go

# ══════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════
VALID_USERNAME = os.getenv("APP_USERNAME", "demo")
VALID_PASSWORD = os.getenv("APP_PASSWORD", "")
COMPANY        = os.getenv("APP_COMPANY", "Demo Company")

CLIENTS = ["CLIENT_A", "CLIENT_B", "CLIENT_C"]
CLIENT_CONFIG = {
    "CLIENT_A"    : {"color": "#0052CC", "desc": "Demo client A",       "light": "#EFF6FF"},
    "CLIENT_B": {"color": "#E63946", "desc": "Demo client B",   "light": "#FFF0F0"},
    "CLIENT_C" : {"color": "#8B6914", "desc": "Demo client C", "light": "#FDF8EE"},
}

CEGID_BLUE   = "#0052CC"
CEGID_ORANGE = "#FF6B35"
CEGID_GREY   = "#F7F8FA"
CEGID_BORDER = "#E4E7EC"
TEXT_PRIMARY = "#101828"
TEXT_SEC     = "#667085"
WHITE        = "#FFFFFF"
SUCCESS      = "#12B76A"
WARNING      = "#F79009"

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ══════════════════════════════════════════════════════════════
# PAGE CONFIG
# ══════════════════════════════════════════════════════════════
_icon_path = os.path.join(_BASE_DIR, "logo.png")
st.set_page_config(
    page_title = "TicketPilot",
    page_icon  = _icon_path if os.path.exists(_icon_path) else "🎫",
    layout     = "wide",
    initial_sidebar_state = "collapsed",
)

# ══════════════════════════════════════════════════════════════
# AGENT LOGO
# ══════════════════════════════════════════════════════════════
@st.cache_data
def get_agent_logo_src() -> str:
    for fname in ["logo.png"]:
        p = os.path.join(_BASE_DIR, fname)
        if os.path.exists(p):
            try:
                with open(p, "rb") as f:
                    data = base64.b64encode(f.read()).decode()
                mime = "image/png" if fname.endswith(".png") else "image/webp"
                return f"data:{mime};base64,{data}"
            except Exception:
                pass
    return ""

AGENT_LOGO_SRC = get_agent_logo_src()

def agent_logo_img(h: int = 40, style: str = "") -> str:
    if AGENT_LOGO_SRC:
        return f'<img src="{AGENT_LOGO_SRC}" style="height:{h}px;object-fit:contain;{style}">'
    return ""

# ══════════════════════════════════════════════════════════════
# CLIENT LOGOS — embedded base64
# ══════════════════════════════════════════════════════════════
def client_logo_img(client: str, height: int = 36) -> str:
    """Returns HTML img tag for client logo, or styled letter fallback."""
    # Logo data injected at runtime from logo files
    logo_path = os.path.join(_BASE_DIR, f"{client.lower()}_logo.png")
    if os.path.exists(logo_path):
        try:
            with open(logo_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            return f'<img src="data:image/png;base64,{b64}" style="height:{height}px;object-fit:contain;max-width:160px;" alt="{client}">'
        except Exception:
            pass
    # Styled letter fallback
    colors = {"CLIENT_A": "#0052CC", "CLIENT_C": "#8B6914", "CLIENT_B": "#E63946"}
    fonts  = {"CLIENT_A": "Inter,sans-serif", "CLIENT_C": "Georgia,serif", "CLIENT_B": "Inter,sans-serif"}
    c  = colors.get(client, "#333")
    fn = fonts.get(client, "Inter,sans-serif")
    return f'<span style="font-size:{int(height*0.8)}px;font-weight:900;color:{c};font-family:{fn};">{client[-1]}</span>'

# ══════════════════════════════════════════════════════════════
# SESSION STATE
# ══════════════════════════════════════════════════════════════
_DEFAULTS = {
    "logged_in"         : False,
    "client_sel"        : None,
    "last_procedure"    : None,
    "current_ticket_id" : None,
    "chat_messages"     : {},
    "active_mode"       : "search",
    "show_chat_id"      : None,
}
for k, v in _DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ══════════════════════════════════════════════════════════════
# CSS
# ══════════════════════════════════════════════════════════════
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

*, *::before, *::after {{ box-sizing: border-box; }}
html, body, [class*="css"], .stApp {{
    font-family: 'Inter', -apple-system, sans-serif !important;
    background: {CEGID_GREY} !important;
    color: {TEXT_PRIMARY} !important;
}}
.main .block-container {{ padding: 0 !important; max-width: 100% !important; }}
#MainMenu, footer, header {{ visibility: hidden; }}
.stDeployButton {{ display: none; }}
section[data-testid="stSidebar"] {{ display: none !important; }}

@keyframes fadeInUp {{
    from {{ opacity: 0; transform: translateY(16px); }}
    to   {{ opacity: 1; transform: translateY(0); }}
}}
@keyframes fadeIn {{
    from {{ opacity: 0; }} to {{ opacity: 1; }}
}}
@keyframes slideInLeft {{
    from {{ opacity: 0; transform: translateX(-16px); }}
    to   {{ opacity: 1; transform: translateX(0); }}
}}

/* INPUTS */
.stTextInput > div > div > input,
.stTextArea  > div > div > textarea {{
    background: {WHITE} !important; color: {TEXT_PRIMARY} !important;
    border: 1.5px solid {CEGID_BORDER} !important;
    border-radius: 12px !important; font-size: 0.9rem !important;
    transition: border-color 0.2s, box-shadow 0.2s !important;
}}
.stTextInput > div > div > input:focus,
.stTextArea  > div > div > textarea:focus {{
    border-color: {CEGID_BLUE} !important;
    box-shadow: 0 0 0 3px {CEGID_BLUE}18 !important;
}}

/* BUTTONS */
.stButton > button {{
    background: {CEGID_BLUE} !important; color: {WHITE} !important;
    border: none !important; border-radius: 12px !important;
    padding: 11px 22px !important; font-size: 0.9rem !important;
    font-weight: 600 !important; width: 100% !important;
    transition: all 0.15s !important;
    box-shadow: 0 2px 8px {CEGID_BLUE}30 !important;
}}
.stButton > button:hover {{
    background: #0044AA !important; transform: translateY(-1px) !important;
    box-shadow: 0 4px 16px {CEGID_BLUE}40 !important;
}}
.stDownloadButton > button {{
    background: {WHITE} !important; color: {CEGID_BLUE} !important;
    border: 1.5px solid {CEGID_BLUE} !important; box-shadow: none !important;
}}

/* TABS */
.stTabs [data-baseweb="tab-list"] {{
    gap: 4px; background: {CEGID_GREY};
    border-radius: 12px; padding: 4px; border: 1px solid {CEGID_BORDER};
}}
.stTabs [data-baseweb="tab"] {{
    border-radius: 8px !important; padding: 8px 22px !important;
    font-size: 0.88rem !important; font-weight: 500 !important;
    color: {TEXT_SEC} !important; background: transparent !important;
    border: none !important;
}}
.stTabs [aria-selected="true"] {{
    background: {WHITE} !important; color: {CEGID_ORANGE} !important;
    font-weight: 700 !important; box-shadow: 0 1px 4px rgba(0,0,0,0.08) !important;
}}

/* STAT CARDS */
.stat-card {{
    background: {WHITE}; border: 1px solid {CEGID_BORDER};
    border-radius: 14px; padding: 20px 24px; text-align: center;
    transition: transform 0.2s, box-shadow 0.2s;
    box-shadow: 0 1px 4px rgba(16,24,40,0.04);
    animation: fadeInUp 0.35s ease both;
}}
.stat-card:hover {{ transform: translateY(-3px); box-shadow: 0 8px 24px rgba(0,82,204,0.12); }}
.stat-num {{ font-size: 2.2rem; font-weight: 900; line-height: 1; letter-spacing: -0.03em; }}
.stat-lbl {{ font-size: 0.75rem; color: {TEXT_SEC}; margin-top: 6px;
             text-transform: uppercase; letter-spacing: 0.06em; font-weight: 600; }}

/* PROCEDURE */
.proc-card {{
    background: {WHITE}; border: 1px solid {CEGID_BORDER};
    border-radius: 16px; overflow: hidden; margin: 20px 0;
    box-shadow: 0 4px 20px rgba(0,82,204,0.08);
    animation: fadeInUp 0.35s ease both;
}}
.sec-diagnostic  {{ background:#EFF6FF; border-left:4px solid {CEGID_BLUE};  padding:20px 28px; border-bottom:1px solid {CEGID_BORDER}; }}
.sec-steps       {{ background:{WHITE};  border-left:4px solid {CEGID_BLUE};  padding:20px 28px; border-bottom:1px solid {CEGID_BORDER}; }}
.sec-warning     {{ background:#FFFBF0; border-left:4px solid {WARNING};      padding:20px 28px; border-bottom:1px solid {CEGID_BORDER}; }}
.sec-validation  {{ background:#F0FFF6; border-left:4px solid {SUCCESS};      padding:20px 28px; border-bottom:1px solid {CEGID_BORDER}; }}
.sec-escalade    {{ background:#F5F3FF; border-left:4px solid #7C3AED;        padding:20px 28px; }}
.sec-title {{ font-size: 0.95rem; font-weight: 800; margin-bottom: 14px; }}
.step-block {{
    background: {WHITE}; border: 1px solid {CEGID_BORDER};
    border-left: 4px solid {CEGID_BLUE}; border-radius: 0 10px 10px 0;
    padding: 14px 18px; margin: 10px 0;
    box-shadow: 0 1px 3px rgba(0,82,204,0.05);
    transition: border-left-color 0.2s, transform 0.15s;
}}
.step-block:hover {{ border-left-color: {CEGID_ORANGE}; transform: translateX(2px); }}
.nav-path {{
    background: #FFF4ED; border-left: 3px solid {CEGID_ORANGE};
    border-radius: 0 6px 6px 0; padding: 7px 12px; margin: 6px 0;
    font-family: 'Courier New', monospace; font-size: 0.83rem;
    color: {CEGID_ORANGE}; font-weight: 600;
}}
.result-ok {{
    background: #F0FFF6; border-left: 3px solid {SUCCESS};
    border-radius: 0 6px 6px 0; padding: 6px 12px; margin: 6px 0;
    font-size: 0.84rem; color: #065F46;
}}
.proc-line {{ padding: 3px 0; font-size: 0.88rem; line-height: 1.75; color: {TEXT_PRIMARY}; }}

/* CONVERSATION — open, no box */
.conv-card {{
    padding: 24px 0; animation: fadeInUp 0.35s ease both;
    max-width: 760px; margin: 0 auto;
}}

/* SOURCES */
.source-chip {{
    display: inline-flex; align-items: center; gap: 5px;
    background: {CEGID_BLUE}0D; color: {CEGID_BLUE};
    border: 1px solid {CEGID_BLUE}25; padding: 4px 12px;
    border-radius: 20px; font-size: 0.78rem; font-weight: 500; margin: 3px;
}}

/* CHAT */
.chat-box {{
    background: {WHITE}; border: 1px solid {CEGID_BORDER};
    border-radius: 16px; overflow: hidden; margin-top: 24px;
    animation: fadeInUp 0.35s ease both;
}}
.chat-head {{
    background: {CEGID_GREY}; border-bottom: 1px solid {CEGID_BORDER};
    padding: 12px 20px; font-weight: 700; font-size: 0.9rem;
}}
.chat-body {{
    padding: 16px 20px; max-height: 400px; overflow-y: auto;
    display: flex; flex-direction: column; gap: 12px;
}}
.msg-user {{
    align-self: flex-end; background: {CEGID_BLUE}; color: white;
    border-radius: 16px 16px 4px 16px; padding: 10px 16px;
    max-width: 72%; font-size: 0.88rem; line-height: 1.5;
    box-shadow: 0 2px 8px {CEGID_BLUE}35;
}}
.msg-bot {{
    align-self: flex-start; background: {CEGID_GREY}; color: {TEXT_PRIMARY};
    border-radius: 16px 16px 16px 4px; padding: 10px 16px;
    max-width: 80%; font-size: 0.88rem; line-height: 1.5;
    border-left: 3px solid {CEGID_ORANGE};
}}

/* LOGIN */
.login-card {{
    background: {WHITE}; border-radius: 24px; padding: 52px 48px;
    max-width: 440px; margin: 60px auto;
    border: 1px solid {CEGID_BORDER};
    box-shadow: 0 8px 40px rgba(0,82,204,0.12);
    border-top: 5px solid {CEGID_ORANGE}; text-align: center;
    animation: fadeInUp 0.4s ease both;
}}

/* CLIENT CARD */
.client-card {{
    background: {WHITE}; border: 2px solid {CEGID_BORDER};
    border-radius: 18px; padding: 28px 24px; text-align: center;
    transition: all 0.2s cubic-bezier(0.4,0,0.2,1);
    animation: fadeInUp 0.35s ease both;
}}
.client-card:hover {{
    transform: translateY(-5px);
    box-shadow: 0 10px 28px rgba(0,82,204,0.15);
}}

/* SEARCH HEADER */
.search-header {{
    border-radius: 18px; padding: 24px 28px 28px;
    margin-bottom: 20px; animation: fadeInUp 0.35s ease both;
    box-shadow: 0 4px 16px rgba(0,0,0,0.1);
}}

::-webkit-scrollbar {{ width: 5px; }}
::-webkit-scrollbar-track {{ background: {CEGID_GREY}; }}
::-webkit-scrollbar-thumb {{ background: {CEGID_BORDER}; border-radius: 3px; }}
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════
def parse_xml_jira(txt: str) -> tuple:
    try:
        root  = ET.fromstring(txt)
        titre = desc = ""
        for item in root.iter("item"):
            for tag in ["summary", "title"]:
                el = item.find(tag)
                if el is not None and el.text:
                    titre = el.text.strip(); break
            el = item.find("description")
            if el is not None and el.text: desc = el.text.strip()
            if titre: break
        if not titre:
            for tag in ["summary", "title"]:
                el = root.find(f".//{tag}")
                if el is not None and el.text: titre = el.text.strip(); break
            el = root.find(".//description")
            if el is not None and el.text: desc = (el.text or "").strip()
        return titre, desc
    except Exception:
        return "", ""


def clean_md(text: str) -> str:
    text = re.sub(r'^#{1,6}\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'\*{1,3}([^*\n]+)\*{1,3}', r'\1', text)
    text = re.sub(r'_{1,2}([^_\n]+)_{1,2}', r'\1', text)
    return text.strip()


def generer_pdf(res: dict) -> bytes:
    import unicodedata
    def strip_emoji(s):
        return "".join(c for c in s if unicodedata.category(c) not in ("So","Sm") or ord(c) < 256)

    client = res.get("client", "CLIENT_A")
    cfg    = CLIENT_CONFIG.get(client, CLIENT_CONFIG["CLIENT_A"])
    r_hex  = cfg["color"].lstrip("#")
    r, g, b = int(r_hex[0:2],16), int(r_hex[2:4],16), int(r_hex[4:6],16)

    pdf = FPDF(); pdf.add_page(); pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_fill_color(r,g,b); pdf.rect(0,0,210,32,"F")
    pdf.set_font("Helvetica","B",15); pdf.set_text_color(255,255,255); pdf.set_y(9)
    pdf.cell(0,8,f"TICKETPILOT - {COMPANY}",align="C")
    pdf.set_font("Helvetica","",9); pdf.set_y(20)
    pdf.cell(0,6,f"Client : {client} | Procedure de Resolution",align="C"); pdf.set_y(38)
    pdf.set_fill_color(247,248,250); pdf.rect(10,pdf.get_y(),190,26,"F")
    pdf.set_font("Helvetica","B",10); pdf.set_text_color(r,g,b); pdf.set_x(14)
    safe_t = res.get("titre","")[:80].encode("latin-1",errors="replace").decode("latin-1")
    pdf.cell(0,8,f"Ticket : {safe_t}"); pdf.ln(9)
    pdf.set_font("Helvetica","",9); pdf.set_text_color(102,112,133); pdf.set_x(14)
    pdf.cell(0,6,f"Date : {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}  |  Type : {res.get('type','?').upper()}"); pdf.ln(14)
    pdf.set_font("Helvetica","B",11); pdf.set_text_color(r,g,b)
    pdf.cell(0,8,"PROCEDURE DE RESOLUTION"); pdf.ln(10)
    proc = clean_md(res.get("procedure",""))
    pdf.set_font("Helvetica","",9); pdf.set_text_color(16,24,40)
    for ligne in proc.split("\n"):
        ligne = strip_emoji(ligne.strip())
        if not ligne: pdf.ln(3); continue
        try:
            safe = ligne.encode("latin-1",errors="replace").decode("latin-1")
            pdf.multi_cell(0,5.5,safe)
        except Exception: continue
    sources = res.get("sources",[])
    if sources:
        pdf.ln(6); pdf.set_font("Helvetica","B",10); pdf.set_text_color(r,g,b)
        pdf.cell(0,7,"SOURCES UTILISEES"); pdf.ln(8)
        pdf.set_font("Helvetica","",9); pdf.set_text_color(102,112,133)
        for src in sources:
            try:
                safe=f"  . {src[:90]}".encode("latin-1",errors="replace").decode("latin-1")
                pdf.cell(0,6,safe); pdf.ln(6)
            except Exception: continue
    pdf.set_y(-14); pdf.set_font("Helvetica","I",7); pdf.set_text_color(152,162,179)
    pdf.cell(0,5,f"TicketPilot - {COMPANY} - Client : {client}",align="C")
    return bytes(pdf.output())


def save_txt(res: dict) -> str:
    client = res.get("client","CLIENT_A")
    folder = os.path.join(_BASE_DIR,"procedures_generees",client)
    os.makedirs(folder,exist_ok=True)
    ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c for c in res.get("titre","") if c.isalnum() or c in " -_").strip().replace(" ","_")[:50]
    path = os.path.join(folder,f"{ts}_{safe}.txt")
    with open(path,"w",encoding="utf-8") as f:
        f.write(f"TICKETPILOT - {COMPANY}\nClient : {client}\n{'='*60}\n")
        f.write(f"Date  : {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}\n")
        f.write(f"Type  : {res.get('type','?').upper()}\nTitre : {res.get('titre','')}\n\n{'='*60}\n\n")
        f.write(f"{res.get('procedure','')}\n\n{'='*60}\n")
        f.write("Sources:\n" + "\n".join(f"  . {s}" for s in res.get("sources",[])))
    return path


def render_downloads(res: dict, key_suffix: str = ""):
    c1, c2, _ = st.columns([1, 1, 2])
    with c1:
        try:
            pdf_b = generer_pdf(res)
            st.download_button("📥 PDF", data=pdf_b,
                file_name=f"proc_{res.get('client','')}_{res.get('titre','')[:25]}.pdf",
                mime="application/pdf", key=f"dl_pdf_{key_suffix}", use_container_width=True)
        except Exception as e:
            st.warning(f"PDF : {e}")
    with c2:
        st.download_button("📄 TXT", data=res.get("procedure","").encode("utf-8"),
            file_name=f"proc_{res.get('client','')}_{res.get('titre','')[:25]}.txt",
            mime="text/plain", key=f"dl_txt_{key_suffix}", use_container_width=True)

# ══════════════════════════════════════════════════════════════
# PROCEDURE RENDERER
# ══════════════════════════════════════════════════════════════
def render_procedure(res: dict):
    client = res.get("client","CLIENT_A")
    cfg    = CLIENT_CONFIG.get(client, CLIENT_CONFIG["CLIENT_A"])
    badge_map = {
        "incident":    "🔴 Incident",
        "question":    "🔵 Question",
        "mixte":       "🟡 Mixte",
        "conversation":"💬 Conversation",
    }
    badge = badge_map.get(res.get("type","mixte"), "🟡 Mixte")

    # ── Conversation : open style, no box ──
    if res.get("type") == "conversation":
        st.markdown(f"""
        <div class="conv-card">
            <div style="display:flex;align-items:flex-start;gap:14px;">
                <div style="background:linear-gradient(135deg,{CEGID_BLUE},{CEGID_ORANGE});
                            color:white;width:40px;height:40px;border-radius:50%;
                            display:flex;align-items:center;justify-content:center;
                            font-size:1.1rem;flex-shrink:0;
                            box-shadow:0 3px 10px {CEGID_BLUE}35;">🤖</div>
                <div style="flex:1;">
                    <div style="font-size:0.78rem;font-weight:700;color:{CEGID_ORANGE};
                                margin-bottom:10px;letter-spacing:0.04em;">
                        TICKETPILOT
                    </div>
                    <div style="font-size:0.96rem;color:{TEXT_PRIMARY};line-height:1.85;white-space:pre-line;">
                        {res.get("procedure","")}
                    </div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        return

    raw   = clean_md(res.get("procedure",""))
    lines = raw.split("\n")

    MARKERS = {
        "🔍": ("diagnostic", "🔍 Diagnostic",              CEGID_BLUE),
        "🛠": ("steps",      "🛠️ Procédure de résolution", CEGID_BLUE),
        "⚠":  ("warning",    "⚠️ Points d'attention",      WARNING),
        "🧪": ("validation", "🧪 Validation finale",        SUCCESS),
        "📞": ("escalade",   "📞 Escalade si non résolu",   "#7C3AED"),
    }
    CSS = {"diagnostic":"sec-diagnostic","steps":"sec-steps","warning":"sec-warning",
           "validation":"sec-validation","escalade":"sec-escalade","intro":"sec-steps"}
    COL = {"diagnostic":CEGID_BLUE,"steps":CEGID_BLUE,"warning":WARNING,
           "validation":SUCCESS,"escalade":"#7C3AED","intro":TEXT_PRIMARY}

    sections = []; cur_type="intro"; cur_title=""; cur_lines=[]
    for line in lines:
        s=line.strip(); matched=False
        for emoji,(stype,stitle,_) in MARKERS.items():
            if s.startswith(emoji) or emoji in s[:6]:
                if cur_lines or cur_title:
                    sections.append({"type":cur_type,"title":cur_title,"lines":cur_lines})
                cur_type,cur_title,cur_lines=stype,stitle,[]; matched=True; break
        if not matched: cur_lines.append(s)
    if cur_lines or cur_title:
        sections.append({"type":cur_type,"title":cur_title,"lines":cur_lines})

    def render_block(lines_list):
        html=""; step_num=0; step_buf=""; in_step=False
        def close_step():
            return f'<div class="step-block">{step_buf}</div>' if step_buf else ""
        for line in lines_list:
            if not line:
                if in_step: html+=close_step(); step_buf=""; in_step=False
                continue
            is_step=bool(re.match(r'^(Étape|Etape|Step)\s+\d+',line,re.I))
            if is_step:
                if in_step: html+=close_step(); step_buf=""
                step_num+=1
                step_buf+=(f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:10px;">'
                           f'<div style="background:linear-gradient(135deg,{CEGID_BLUE},{CEGID_ORANGE});'
                           f'color:white;width:26px;height:26px;border-radius:50%;'
                           f'display:flex;align-items:center;justify-content:center;'
                           f'font-size:0.78rem;font-weight:800;flex-shrink:0;">{step_num}</div>'
                           f'<span style="font-weight:700;color:{CEGID_BLUE};font-size:0.92rem;">{line}</span></div>')
                in_step=True
            elif line.startswith("📍"):
                nav=line.replace("📍","").strip()
                block=f'<div class="nav-path">📍 {nav}</div>'
                if in_step: step_buf+=block
                else: html+=block
            elif line.startswith("▶"):
                act=re.sub(r'^▶️?\s*','',line).strip()
                block=f'<div class="proc-line" style="padding-left:8px;border-left:2px solid {CEGID_BORDER};margin:3px 0;">▶ {act}</div>'
                if in_step: step_buf+=block
                else: html+=block
            elif line.startswith("✔"):
                val=re.sub(r'^✔️?\s*','',line).strip()
                block=f'<div class="result-ok">✔ {val}</div>'
                if in_step: step_buf+=block
                else: html+=block
            elif line.startswith("✏"):
                fld=re.sub(r'^✏️?\s*','',line).strip()
                block=f'<div style="padding:3px 8px;font-size:0.85rem;color:{TEXT_SEC};font-style:italic;">✏ {fld}</div>'
                if in_step: step_buf+=block
                else: html+=block
            elif line.startswith("---"):
                if in_step: html+=close_step(); step_buf=""; in_step=False
                html+=f'<hr style="border:none;border-top:1px solid {CEGID_BORDER};margin:12px 0;">'
            elif re.match(r'^[-•·]\s',line):
                txt=re.sub(r'^[-•·]\s+','',line)
                block=f'<div style="padding:3px 0 3px 12px;font-size:0.88rem;color:{TEXT_PRIMARY};">· {txt}</div>'
                if in_step: step_buf+=block
                else: html+=block
            else:
                block=f'<div class="proc-line">{line}</div>'
                if in_step: step_buf+=block
                else: html+=block
        if in_step and step_buf: html+=close_step()
        return html

    body=""
    for sec in sections:
        content=render_block(sec["lines"])
        if not content.strip(): continue
        css=CSS.get(sec["type"],"sec-steps"); col=COL.get(sec["type"],TEXT_PRIMARY)
        title_h=f'<div class="sec-title" style="color:{col};">{sec["title"]}</div>' if sec["title"] else ""
        body+=f'<div class="{css}">{title_h}{content}</div>'

    st.markdown(f"""
    <div class="proc-card">
        <div style="background:linear-gradient(135deg,{cfg['color']} 0%,{CEGID_ORANGE} 100%);
                    padding:18px 28px;display:flex;align-items:center;justify-content:space-between;">
            <span style="color:white;font-size:1rem;font-weight:800;">✅ Procédure — {client}</span>
            <span style="background:rgba(255,255,255,0.2);color:white;padding:4px 14px;
                         border-radius:20px;font-size:0.78rem;font-weight:600;">{badge}</span>
        </div>
        <div>{body}</div>
    </div>
    """, unsafe_allow_html=True)

    sources = list(dict.fromkeys(res.get("sources",[])))
    if sources:
        chips = "".join(f'<span class="source-chip">📄 {s[:45]}</span>' for s in sources)
        st.markdown(
            f'<div style="background:{CEGID_GREY};border:1px solid {CEGID_BORDER};'
            f'border-radius:0 0 16px 16px;padding:14px 28px 18px;margin-top:-20px;">'
            f'<div style="font-size:0.75rem;font-weight:700;color:{TEXT_SEC};'
            f'text-transform:uppercase;letter-spacing:0.06em;margin-bottom:8px;">📚 Sources utilisées</div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:4px;">{chips}</div></div>',
            unsafe_allow_html=True
        )

# ══════════════════════════════════════════════════════════════
# CHATBOT
# ══════════════════════════════════════════════════════════════
def render_chatbot(ticket_id: int, procedure: str):
    key = f"chat_{ticket_id}"
    if key not in st.session_state.chat_messages:
        st.session_state.chat_messages[key] = [{
            "role": "assistant",
            "content": "Procédure générée ✅ — Avez-vous des questions sur les étapes ?"
        }]
    chat = st.session_state.chat_messages[key]
    msgs = "".join(
        f'<div class="{"msg-user" if m["role"]=="user" else "msg-bot"}">{m["content"]}</div>'
        for m in chat
    )
    st.markdown(f"""
    <div class="chat-box">
        <div class="chat-head">💬 Questions sur la procédure</div>
        <div class="chat-body">{msgs}</div>
    </div>
    """, unsafe_allow_html=True)
    c1, c2 = st.columns([6, 1])
    with c1:
        q = st.text_input("", placeholder="Posez votre question...",
                          key=f"ci_{ticket_id}", label_visibility="collapsed")
    with c2:
        send = st.button("→", key=f"cs_{ticket_id}")
    if send and q.strip():
        with st.spinner("..."):
            try:
                client_api = get_mistral_client()
                history = [{"role":"system","content":(
                    f"Tu es un expert CEGID Y2 TMA chez {COMPANY}. "
                    f"Réponds précisément aux questions sur la procédure.\nPROCÉDURE:\n{procedure[:2500]}"
                )}]
                for m in chat[-6:]: history.append({"role":m["role"],"content":m["content"]})
                history.append({"role":"user","content":q})
                resp   = client_api.chat.complete(model="mistral-large-latest",messages=history,max_tokens=500,temperature=0.2)
                answer = resp.choices[0].message.content.strip()
                chat.append({"role":"user","content":q}); chat.append({"role":"assistant","content":answer})
                st.session_state.chat_messages[key] = chat
                try:
                    _,_,sauvegarder_message,_ = get_db()
                    sauvegarder_message(ticket_id,"user",q); sauvegarder_message(ticket_id,"assistant",answer)
                except Exception: pass
                st.rerun()
            except Exception as e:
                st.error(f"Erreur chatbot : {e}")

# ══════════════════════════════════════════════════════════════
# ANALYSE
# ══════════════════════════════════════════════════════════════
def run_analyse(titre: str, desc: str, client: str):
    from rag import est_message_informel
    analyser_ticket, _, _ = get_rag()

    # Réponse instantanée si message informel
    if est_message_informel(titre) or est_message_informel(f"{titre} {desc}".strip()):
        res = analyser_ticket(titre, desc, client=client)
        res["utilisateur"] = VALID_USERNAME
        st.session_state.last_procedure    = res
        st.session_state.current_ticket_id = 0
        st.rerun(); return

    prog = st.progress(0, text="Initialisation...")
    try:
        prog.progress(15, text="🔍 Recherche FAISS...")
        prog.progress(45, text="🌐 Consultation CEGID Y2...")
        res = analyser_ticket(titre, desc, client=client)
        prog.progress(85, text="📝 Finalisation...")
        res["utilisateur"] = VALID_USERNAME
        try:
            sauvegarder_ticket, _, _, _ = get_db()
            tid = sauvegarder_ticket(VALID_USERNAME, res)
            save_txt(res)
            st.session_state.current_ticket_id = tid
        except Exception as e:
            st.warning(f"DB: {e}"); st.session_state.current_ticket_id = 0
        st.session_state.last_procedure = res
        prog.progress(100, text="✅ Terminé !")
        st.rerun()
    except Exception as e:
        prog.empty(); st.error(f"❌ Erreur : {e}"); st.exception(e)

# ══════════════════════════════════════════════════════════════
# LOGIN
# ══════════════════════════════════════════════════════════════
def page_login():
    st.markdown(f"""
    <div class="login-card">
        <div style="display:flex;justify-content:center;margin-bottom:22px;">
            {agent_logo_img(68,"filter:drop-shadow(0 4px 14px rgba(0,82,204,0.22));")}
        </div>
        <div style="font-size:1.55rem;font-weight:900;color:{TEXT_PRIMARY};margin-bottom:6px;letter-spacing:-0.02em;">
            TicketPilot
        </div>
        <div style="font-size:0.87rem;color:{TEXT_SEC};margin-bottom:28px;">
            {COMPANY} · Connectez-vous pour continuer
        </div>
        <hr style="border:none;border-top:1px solid {CEGID_BORDER};margin-bottom:24px;">
    </div>
    """, unsafe_allow_html=True)
    _, col, _ = st.columns([1, 1.5, 1])
    with col:
        with st.form("login_form"):
            username  = st.text_input("👤 Username", placeholder=VALID_USERNAME)
            password  = st.text_input("🔒 Password", type="password", placeholder="••••••••")
            submitted = st.form_submit_button("Se connecter →", use_container_width=True)
            if submitted:
                if not VALID_PASSWORD:
                    st.error("❌ APP_PASSWORD n'est pas défini. Voir .env.example.")
                elif username.strip().lower() == VALID_USERNAME.lower() and password == VALID_PASSWORD:
                    st.session_state.logged_in = True; st.rerun()
                else:
                    st.error("❌ Identifiants incorrects.")
        st.markdown(f'<div style="text-align:center;font-size:0.75rem;color:{TEXT_SEC};margin-top:14px;">{COMPANY} · Powered by Mistral AI + RAG</div>', unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════
# NAVBAR
# ══════════════════════════════════════════════════════════════
def render_navbar(client: str = None):
    cfg = CLIENT_CONFIG.get(client, {}) if client else {}
    cl, cc, cr = st.columns([3, 2, 3])
    with cl:
        st.markdown(f"""
        <div style="display:flex;align-items:center;gap:10px;padding:10px 8px;">
            <div>
                <div style="font-weight:900;font-size:1rem;color:{TEXT_PRIMARY};letter-spacing:-0.02em;">{COMPANY}</div>
                <div style="font-size:0.72rem;color:{TEXT_SEC};">TicketPilot · ERP Cegid Y2</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    with cc:
        st.markdown(
            f'<div style="display:flex;justify-content:center;padding:8px 0;">'
            f'{agent_logo_img(42,"filter:drop-shadow(0 2px 8px rgba(0,82,204,0.18));")} </div>',
            unsafe_allow_html=True)
    with cr:
        client_pill = ""
        if client and cfg:
            client_pill = (f'<span style="background:{cfg["color"]}15;color:{cfg["color"]};'
                           f'padding:5px 12px;border-radius:20px;font-size:0.82rem;font-weight:700;'
                           f'border:1px solid {cfg["color"]}30;margin-right:8px;">{client}</span>')
        st.markdown(
            f'<div style="display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:10px 8px;">'
            f'{client_pill}<span style="background:{CEGID_BLUE}12;color:{CEGID_BLUE};padding:6px 14px;'
            f'border-radius:20px;font-size:0.8rem;font-weight:600;border:1px solid {CEGID_BLUE}25;">👤 {VALID_USERNAME}</span></div>',
            unsafe_allow_html=True)
    st.markdown(f'<div style="height:3px;background:{CEGID_ORANGE};margin-top:-8px;"></div>', unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════
# PAGE SÉLECTION CLIENT
# ══════════════════════════════════════════════════════════════
def page_select_client():
    render_navbar()
    st.markdown('<div style="padding:0 48px;">', unsafe_allow_html=True)
    st.markdown('<div style="height:36px;"></div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div style="font-size:1.45rem;font-weight:900;color:{TEXT_PRIMARY};margin-bottom:8px;letter-spacing:-0.02em;">
        Sélectionnez un client
    </div>
    <div style="font-size:0.88rem;color:{TEXT_SEC};margin-bottom:28px;">
        Choisissez le client pour lequel vous souhaitez traiter les tickets d'incident
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3, gap="large")
    for col, client in zip([c1, c2, c3], CLIENTS):
        cfg  = CLIENT_CONFIG[client]
        logo = client_logo_img(client, height=38)
        with col:
            st.markdown(f"""
            <div class="client-card" style="border-color:{cfg['color']}30;">
                <div style="display:flex;justify-content:center;align-items:center;height:56px;margin-bottom:14px;">
                    {logo}
                </div>
                <div style="font-size:1.1rem;font-weight:800;color:{TEXT_PRIMARY};letter-spacing:-0.01em;">{client}</div>
                <div style="font-size:0.82rem;color:{TEXT_SEC};margin-top:5px;">{cfg['desc']}</div>
            </div>
            """, unsafe_allow_html=True)
            st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
            if st.button(f"Accéder →", key=f"sel_{client}", use_container_width=True):
                st.session_state.client_sel     = client
                st.session_state.last_procedure = None
                st.session_state.active_mode    = "search"
                st.rerun()

    st.markdown('<div style="height:32px;"></div>', unsafe_allow_html=True)
    _, col_out, _ = st.columns([2, 1, 2])
    with col_out:
        if st.button("🚪 Se déconnecter", key="btn_logout_select", use_container_width=True):
            st.session_state.logged_in = False; st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════
# TAB — RECHERCHE
# ══════════════════════════════════════════════════════════════
def tab_recherche():
    client = st.session_state.client_sel
    cfg    = CLIENT_CONFIG.get(client, CLIENT_CONFIG["CLIENT_A"])
    logo   = client_logo_img(client, height=26)

    st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="search-header" style="background:linear-gradient(135deg,{cfg['color']} 0%,{CEGID_ORANGE} 100%);">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:5px;">
            {logo}
            <div style="color:white;font-size:1.2rem;font-weight:800;letter-spacing:-0.01em;">
                Comment puis-je vous aider ?
            </div>
        </div>
        <div style="color:rgba(255,255,255,0.75);font-size:0.87rem;">
            Posez une question, dites bonjour, ou soumettez un ticket d'incident
        </div>
    </div>
    """, unsafe_allow_html=True)

    with st.form("search_form", clear_on_submit=False):
        query = st.text_input("",
            placeholder="Ex : Bonjour ! / Erreur de synchronisation / Comment paramétrer une caisse Y2 ?",
            label_visibility="collapsed", key="search_input")
        go = st.form_submit_button("🔍 Rechercher", use_container_width=True)

    st.markdown('<div style="height:4px;"></div>', unsafe_allow_html=True)
    col_nt, col_back, _ = st.columns([2, 2, 3])
    with col_nt:
        if st.button("📋 Nouveau Ticket d'incident", key="btn_new_ticket", use_container_width=True):
            st.session_state.active_mode    = "ticket"
            st.session_state.last_procedure = None; st.rerun()
    with col_back:
        if st.button("🔄 Changer de client", key="btn_change_client_search", use_container_width=True):
            st.session_state.client_sel     = None
            st.session_state.last_procedure = None; st.rerun()

    if go and query.strip():
        run_analyse(query.strip(), query.strip(), client)

    if st.session_state.last_procedure and not go:
        res = st.session_state.last_procedure
        if res.get("client") == client:
            render_procedure(res)
            if res.get("type") != "conversation":
                render_downloads(res, key_suffix="search")
            render_chatbot(st.session_state.current_ticket_id or 0, res.get("procedure",""))

# ══════════════════════════════════════════════════════════════
# TAB — TICKET FORM
# ══════════════════════════════════════════════════════════════
def tab_ticket():
    client = st.session_state.client_sel
    st.markdown('<div style="height:12px;"></div>', unsafe_allow_html=True)
    col_back, _ = st.columns([1, 4])
    with col_back:
        if st.button("← Retour à la recherche", key="btn_back_search", use_container_width=True):
            st.session_state.active_mode    = "search"
            st.session_state.last_procedure = None; st.rerun()
    st.markdown(f'<div style="font-size:1.1rem;font-weight:800;margin:16px 0 12px;color:{TEXT_PRIMARY};">📋 Ticket d\'incident — {client}</div>', unsafe_allow_html=True)

    mode     = st.radio("Mode", ["✏️ Saisie manuelle", "📋 XML depuis Jira"], horizontal=True)
    titre    = desc = ""
    analyser = False

    if "manuelle" in mode:
        with st.form("ticket_form_manuel"):
            titre = st.text_input("📌 Titre du ticket", placeholder="Ex : Erreur lors de la clôture caisse")
            st.markdown('<div style="height:4px;"></div>', unsafe_allow_html=True)
            desc  = st.text_area("📝 Description",
                placeholder="Décris le problème :\n· Module concerné\n· Message d'erreur exact\n· Environnement (PROD/TEST)",
                height=200)
            st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
            analyser = st.form_submit_button("🔍 Analyser et générer la procédure", use_container_width=True)
        if analyser and not (titre and desc):
            st.warning("⚠️ Titre et description requis")
    else:
        st.markdown(f'<div style="background:#FFF8F0;border-left:3px solid {CEGID_ORANGE};border-radius:0 10px 10px 0;padding:10px 14px;margin-bottom:12px;font-size:0.85rem;color:{TEXT_SEC};">💡 Dans Jira : ouvrez le ticket → <strong>···</strong> → <strong>Exporter XML</strong> → copiez ici</div>', unsafe_allow_html=True)
        xml_text = st.text_area("📋 Texte XML",
            placeholder="<item>\n  <summary>Titre</summary>\n  <description>...</description>\n</item>",
            height=200, key="xml_input")
        if xml_text.strip():
            titre, desc = parse_xml_jira(xml_text.strip())
            if titre:
                st.success(f"✅ Extrait : **{titre[:60]}**")
                if st.checkbox("✏️ Modifier", key="chk_modifier"):
                    titre = st.text_input("Titre", value=titre, key="xml_titre")
                    desc  = st.text_area("Description", value=desc, height=140, key="xml_desc")
            else:
                st.warning("⚠️ Format XML non reconnu.")
                titre = "Ticket Jira"; desc = xml_text.strip()
                titre = st.text_input("📌 Titre", value=titre, key="xml_titre_fb")
                desc  = st.text_area("📝 Description", value=desc, height=140, key="xml_desc_fb")
        st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
        analyser = st.button("🔍 Analyser et générer la procédure", key="btn_analyser_xml",
                             disabled=not(titre and desc), use_container_width=True)
        if not (titre and desc): st.caption("⚠️ Titre et description requis")

    if analyser and titre and desc:
        run_analyse(titre, desc, client)

    if st.session_state.last_procedure and not analyser:
        res = st.session_state.last_procedure
        if res.get("client") == client:
            render_procedure(res)
            if res.get("type") != "conversation":
                render_downloads(res, key_suffix="ticket")
            render_chatbot(st.session_state.current_ticket_id or 0, res.get("procedure",""))

# ══════════════════════════════════════════════════════════════
# TAB — HISTORIQUE
# ══════════════════════════════════════════════════════════════
def tab_historique():
    client = st.session_state.client_sel
    st.markdown('<div style="height:20px;"></div>', unsafe_allow_html=True)
    try:
        _, get_tous_tickets, _, _ = get_db()
        tickets = get_tous_tickets(client=client)
    except Exception as e:
        st.error(f"❌ Erreur chargement historique : {e}"); return
    if not tickets:
        st.info(f"📭 Aucun ticket pour {client} pour le moment."); return
    col_f, _ = st.columns([1, 3])
    with col_f:
        filtre = st.selectbox("Filtrer", ["Tous","incident","question","mixte"])
    filtered = tickets if filtre == "Tous" else [t for t in tickets if t["type"] == filtre]
    st.markdown(f'<div style="font-size:0.84rem;color:{TEXT_SEC};margin:8px 0 14px;"><strong>{len(filtered)}</strong> ticket(s) — {client}</div>', unsafe_allow_html=True)
    for tk in filtered:
        badge = {"incident":"🔴","question":"🔵","mixte":"🟡","conversation":"💬"}.get(tk["type"],"⚪")
        with st.expander(f'{badge}  {tk["titre"][:65]}  ·  {tk["date"][:16]}'):
            st.markdown('<div style="height:6px;"></div>', unsafe_allow_html=True)
            render_procedure(tk)
            if tk.get("type") != "conversation":
                render_downloads(tk, key_suffix=f"hist_{tk['id']}")
            if st.button("💬 Discuter", key=f"co_{tk['id']}"):
                st.session_state.show_chat_id = tk["id"]
            if st.session_state.show_chat_id == tk["id"]:
                render_chatbot(tk["id"], tk.get("procedure",""))

# ══════════════════════════════════════════════════════════════
# TAB — STATISTIQUES
# ══════════════════════════════════════════════════════════════
def tab_stats():
    client = st.session_state.client_sel
    st.markdown('<div style="height:20px;"></div>', unsafe_allow_html=True)
    try:
        _, _, _, get_statistiques = get_db()
        s_cli = get_statistiques(client=client)
        s_all = get_statistiques()
    except Exception as e:
        st.error(f"❌ Erreur statistiques : {e}"); return
    go  = get_plotly()
    cfg = CLIENT_CONFIG.get(client, CLIENT_CONFIG["CLIENT_A"])
    logo = client_logo_img(client, height=24)

    # Header
    st.markdown(f"""
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;">
        {logo}
        <div style="font-size:0.82rem;font-weight:700;color:{TEXT_SEC};text-transform:uppercase;letter-spacing:0.07em;">
            Statistiques — {client}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Stat cards
    c1, c2, c3, c4 = st.columns(4, gap="medium")
    for col, val, lbl, color in [
        (c1, s_cli["total"],     "Total",     cfg["color"]),
        (c2, s_cli["incidents"], "Incidents", CEGID_ORANGE),
        (c3, s_cli["questions"], "Questions", SUCCESS),
        (c4, s_cli["mixtes"],    "Mixtes",    "#6941C6"),
    ]:
        col.markdown(f'<div class="stat-card"><div class="stat-num" style="color:{color};">{val}</div><div class="stat-lbl">{lbl}</div></div>', unsafe_allow_html=True)

    st.markdown('<div style="height:24px;"></div>', unsafe_allow_html=True)
    col_a, col_b = st.columns(2, gap="large")

    with col_a:
        st.markdown(f'<div style="font-size:0.95rem;font-weight:800;margin-bottom:12px;color:{TEXT_PRIMARY};">🔁 Tickets fréquents</div>', unsafe_allow_html=True)
        if s_cli["tickets_frequents"]:
            titres = [t[:35]+"..." if len(t)>35 else t for t,_ in s_cli["tickets_frequents"]]
            counts = [c for _,c in s_cli["tickets_frequents"]]
            fig = go.Figure(go.Bar(x=counts, y=titres, orientation="h",
                marker_color=cfg["color"], marker_line_width=0, text=counts, textposition="outside"))
            fig.update_layout(height=260, margin=dict(l=0,r=30,t=10,b=10),
                paper_bgcolor="white", plot_bgcolor="white",
                xaxis=dict(showgrid=True,gridcolor="#F0F0F0"),
                yaxis=dict(autorange="reversed"), font=dict(family="Inter",size=11))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("Aucun ticket pour l'instant")

    with col_b:
        st.markdown(f'<div style="font-size:0.95rem;font-weight:800;margin-bottom:12px;color:{TEXT_PRIMARY};">📄 Sources populaires</div>', unsafe_allow_html=True)
        if s_cli["sources_populaires"]:
            srcs   = [s[:30]+"..." if len(s)>30 else s for s,_ in s_cli["sources_populaires"]]
            counts = [c for _,c in s_cli["sources_populaires"]]
            fig2   = go.Figure(go.Bar(x=counts, y=srcs, orientation="h",
                marker_color=CEGID_BLUE, marker_line_width=0, text=counts, textposition="outside"))
            fig2.update_layout(height=260, margin=dict(l=0,r=30,t=10,b=10),
                paper_bgcolor="white", plot_bgcolor="white",
                xaxis=dict(showgrid=True,gridcolor="#F0F0F0"),
                yaxis=dict(autorange="reversed"), font=dict(family="Inter",size=11))
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.caption("Aucune source utilisée")

    st.markdown(f'<div style="font-size:0.95rem;font-weight:800;margin:20px 0 12px;color:{TEXT_PRIMARY};">📈 Activité — 7 derniers jours</div>', unsafe_allow_html=True)
    evol   = s_cli.get("evolution_7j",[])
    dates  = [d["date"]  for d in evol]
    counts = [d["count"] for d in evol]
    colors = [cfg["color"] if c>0 else CEGID_BORDER for c in counts]
    fig3   = go.Figure(go.Bar(x=dates, y=counts, marker_color=colors, marker_line_width=0,
        text=[str(c) if c>0 else "" for c in counts], textposition="outside"))
    fig3.update_layout(height=260, margin=dict(l=20,r=20,t=10,b=20),
        paper_bgcolor="white", plot_bgcolor="white",
        yaxis=dict(showgrid=True,gridcolor="#F0F0F0",rangemode="tozero",
                   range=[0, max(counts)*1.4+1] if any(c>0 for c in counts) else [0,5]),
        xaxis=dict(showgrid=False), font=dict(family="Inter",size=12))
    st.plotly_chart(fig3, use_container_width=True)

    rep = s_all.get("repartition_clients",{})
    if rep and any(v>0 for v in rep.values()):
        st.markdown(f'<div style="font-size:0.95rem;font-weight:800;margin:20px 0 12px;color:{TEXT_PRIMARY};">🌐 Répartition globale par client</div>', unsafe_allow_html=True)
        colors_rep = [CLIENT_CONFIG.get(c,{"color":CEGID_BLUE})["color"] for c in rep.keys()]
        fig4 = go.Figure(go.Pie(labels=list(rep.keys()), values=list(rep.values()),
            marker_colors=colors_rep, hole=0.4, textinfo="label+percent",
            textfont=dict(family="Inter",size=13)))
        fig4.update_layout(height=280, margin=dict(l=0,r=0,t=10,b=10),
            paper_bgcolor="white", font=dict(family="Inter",size=12))
        st.plotly_chart(fig4, use_container_width=True)

    st.markdown('<div style="height:20px;"></div>', unsafe_allow_html=True)
    st.markdown(f'<div style="font-size:0.8rem;font-weight:700;color:{TEXT_SEC};text-transform:uppercase;letter-spacing:0.07em;margin-bottom:10px;">Actions</div>', unsafe_allow_html=True)
    cr, cl, cc, cd, _ = st.columns([1,1,1,1,1])
    with cr:
        if st.button("🔄 Rebuild FAISS", key="stats_rebuild_all", use_container_width=True):
            with st.spinner("Reconstruction..."):
                try: _, build_vs, _ = get_rag(); build_vs(); st.success("✅ Base reconstruite !")
                except Exception as e: st.error(f"❌ {e}")
    with cl:
        if st.button(f"🔄 Rebuild {client}", key="stats_rebuild_client", use_container_width=True):
            with st.spinner(f"Rebuild {client}..."):
                try: _,_,rebuild_fn = get_rag(); rebuild_fn(client); st.success(f"✅ {client} reindexé !")
                except Exception as e: st.error(f"❌ {e}")
    with cc:
        if st.button("🔄 Changer client", key="stats_change_client", use_container_width=True):
            st.session_state.client_sel = None; st.session_state.last_procedure = None; st.rerun()
    with cd:
        if st.button("🚪 Déconnecter", key="stats_logout", use_container_width=True):
            for k,v in _DEFAULTS.items(): st.session_state[k] = v; st.rerun()

# ══════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════
def main():
    if not st.session_state.logged_in:
        page_login(); return
    if not st.session_state.client_sel:
        page_select_client(); return

    client = st.session_state.client_sel
    render_navbar(client)

    st.markdown('<div style="padding:0 48px;">', unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs([
        "🔍 Recherche & Tickets",
        "📚 Historique",
        "📊 Statistiques",
    ])
    with tab1:
        if st.session_state.active_mode == "ticket": tab_ticket()
        else: tab_recherche()
    with tab2:
        tab_historique()
    with tab3:
        tab_stats()

    st.markdown("</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
