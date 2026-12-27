"""One-step launcher: installs, configures, indexes and starts TicketPilot."""
import os, subprocess, sys, threading, venv, webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ["PYTHONUTF8"] = "1"
VENV = ROOT / "venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
DONE = VENV / ".installed"


def run(*args):
    subprocess.run([str(PY), *args], check=True)


def ask(label):
    while True:
        value = input(label).strip()
        if value:
            return value


def main():
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or later is required: https://www.python.org/downloads/")
    if not PY.exists():
        print("[1/4] Creating the environment...")
        venv.create(VENV, with_pip=True)
    if not DONE.exists():
        print("[2/4] Installing libraries. The first time is slow, leave this window open...")
        run("-m", "pip", "install", "-r", "requirements.txt")
        DONE.touch()
    if not (ROOT / ".env").exists():
        print("[3/4] Your settings are saved only in the .env file on this computer.")
        values = {"MISTRAL_API_KEY": ask("  Paste your NEW Mistral key: "),
                  "APP_PASSWORD": ask("  Choose a password for the app: "),
                  "APP_USERNAME": "demo", "APP_COMPANY": "Demo Company"}
        code = ("import json,sys;from dotenv import set_key\n"
                "for k,v in json.load(sys.stdin).items(): set_key('.env',k,v)")
        import json
        subprocess.run([str(PY), "-c", code], input=json.dumps(values), text=True, check=True)
    if not (ROOT / "vectorstore").exists():
        print("[4/4] Indexing the documents in data/ ...")
        run("rag.py", "--build")
        if not (ROOT / "vectorstore").exists():
            sys.exit("No index was created. Put a document in data/CLIENT_A and try again.")
    print("\nStarting TicketPilot at http://localhost:8501 (username: demo)")
    print("Close this window to stop the app.\n")
    threading.Timer(6, webbrowser.open, ["http://localhost:8501"]).start()
    run("-m", "streamlit", "run", "app.py", "--server.headless", "true",
        "--server.address", "localhost", "--server.port", "8501",
        "--browser.gatherUsageStats", "false")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f"\nA step failed (code {e.returncode}). Copy the error above.")
    except KeyboardInterrupt:
        pass
