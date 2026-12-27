"""Create one Label Studio project per annotator and import the pilot messages.

Run create-projects.bat while Label Studio is running. It asks for your Label Studio
e-mail and password (sent only to Label Studio on this computer, never saved).

Each annotator gets their own project so that nobody sees anyone else's labels.
"""
import getpass
import json
import sys
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
URL = "http://localhost:8080"
INSTRUCTION = ("Label alone and without AI tools. Follow the Annotation Guidelines (v0.1). "
               "Do not open links or call numbers. Some messages contain threats or blackmail: "
               "you may stop at any time.")


class LabelStudio:
    def __init__(self, email, password, url=URL):
        self.url, self.s = url, requests.Session()
        self.s.get(f"{url}/user/login/", timeout=30).raise_for_status()
        self.s.post(f"{url}/user/login/", timeout=30, headers={"Referer": url}, data={
            "email": email, "password": password, "csrfmiddlewaretoken": self.s.cookies.get("csrftoken")})
        if self.s.get(f"{url}/api/current-user/whoami", timeout=30).status_code != 200:
            raise SystemExit("Login failed. Check the e-mail and password you used to sign up in Label Studio.")

    def call(self, method, path, **kw):
        r = self.s.request(method, self.url + path, timeout=120, headers={
            "X-CSRFToken": self.s.cookies.get("csrftoken"), "Referer": self.url}, **kw)
        if not r.ok:
            raise SystemExit(f"Label Studio refused {path}: {r.status_code} {r.text[:400]}")
        return r.json() if r.content else None

    def titles(self):
        return {p["title"] for p in self.call("GET", "/api/projects?page_size=1000")["results"]}

    def create(self, title, files):
        if title in self.titles():
            print(f"  '{title}' already exists, skipped")
            return None
        tasks = [t for f in files for t in json.loads((HERE / f).read_text("utf-8"))]
        pid = self.call("POST", "/api/projects", json={
            "title": title, "label_config": (HERE / "label_config.xml").read_text("utf-8"),
            "expert_instruction": INSTRUCTION, "show_instruction": True, "show_skip_button": False,
            "sampling": "Sequential sampling", "maximum_annotations": 1})["id"]
        self.call("POST", f"/api/projects/{pid}/import", json=tasks)
        # Start each annotation from the pre-filled language and script.
        self.call("PATCH", f"/api/projects/{pid}", json={"model_version": "prefill", "show_collab_predictions": True})
        print(f"  created '{title}' with {len(tasks)} messages: {self.url}/projects/{pid}/data")
        return pid


def yes(q):
    return input(q + " (y/n): ").strip().lower().startswith("y")


def main():
    try:
        requests.get(URL, timeout=10)
    except requests.RequestException:
        raise SystemExit("Label Studio is not running. Start start-label-studio.bat first.")
    ls = LabelStudio(input("Label Studio e-mail: ").strip(), getpass.getpass("Password (hidden): "))
    if (HERE / "train" / "check_100.json").exists() and yes("Create the project for checking 100 AI labels?"):
        ls.create("Check AI labels", ["train/check_100.json"])
    if (HERE / "pilot" / "check_test_200.json").exists() and yes("Create the project for checking the 200 AI-labelled test messages?"):
        ls.create("Check AI labels - test 200", ["pilot/check_test_200.json"])
    names = [n.strip() for n in input("Your name, to label the test messages (or press Enter to skip): ").split(",") if n.strip()]
    for name in names:
        files = ["pilot/pilot_core_150.json"]
        if yes(f"Does {name} understand Tamil?"):
            files.append("pilot/pilot_tamil_25.json")
        if yes(f"Does {name} understand Telugu?"):
            files.append("pilot/pilot_telugu_25.json")
        ls.create(f"Pilot - {name}", files)


if __name__ == "__main__":
    sys.exit(main())
