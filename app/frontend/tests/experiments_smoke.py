"""Run after npm.cmd run build. Pass firefox to use Playwright Firefox."""

import json
import re
import subprocess
import sys
from pathlib import Path
from socket import socket
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import Request, urlopen

from playwright.sync_api import expect, sync_playwright

FRONTEND = Path(__file__).resolve().parents[1]
ROOT = FRONTEND.parents[1]

def unused_port():
    with socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return str(listener.getsockname()[1])


def wait_for(url, process):
    deadline = monotonic() + 15
    while monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except URLError:
            sleep(.2)
    raise RuntimeError(f"Service unavailable: {url}")


def verify(page, interrupted, url):
    polls = []
    page.on("request", lambda req: polls.append(req.url) if req.url.endswith("/status") else None)
    page.goto(f"{url}/experiments")
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Aller au contenu")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_role("main")).to_be_focused()
    page.get_by_role("combobox", name=re.compile(r"^Valeurs de K")).select_option("custom")
    page.get_by_label("K personnalisés").fill("5, 180")
    expect(page.get_by_label("K personnalisés")).to_have_attribute("aria-invalid", "true")
    expect(page.get_by_text("Valeurs de K invalides.", exact=False)).to_be_visible()
    expect(page.get_by_role("button", name="Lancer l’expérience")).to_be_disabled()
    page.get_by_label("K personnalisés").fill("5, 10, 25")
    page.get_by_role("button", name="Lancer l’expérience").click()
    expect(page).to_have_url(re.compile(r"run=[0-9a-f-]+"))
    first = page.url.split("run=")[1]
    page.reload()
    expect(page.locator(".run-progress code")).to_have_text(first)
    page.get_by_role("link", name="À propos").click()
    page.get_by_role("link", name="Expériences", exact=True).click()
    expect(page.locator(".run-progress code")).to_have_text(first)
    expect(page.get_by_role("heading", name="Résultats de l’expérience")).to_be_visible(timeout=120_000)
    assert sum(first in url for url in polls) >= 2
    expect(page.get_by_text("179 requêtes évaluables", exact=False)).to_be_visible()
    expect(page.get_by_label("Évolution selon K")).to_be_visible()
    chart = page.get_by_role("region", name="Évolution selon K")
    assert len(set(chart.locator("polyline").evaluate_all(
        "(lines) => lines.map(line => line.getAttribute('stroke-dasharray'))"
    ))) == 6
    chart.get_by_text("Valeurs des courbes pour tous les K", exact=True).press("Enter")
    expect(chart.get_by_role("table")).to_be_visible()
    expect(page.get_by_label("Résultats par catégorie")).to_be_visible()
    expect(page.get_by_label("Exemples de recherche")).to_be_visible()
    poll_count = len(polls)
    page.wait_for_timeout(1400)
    assert len(polls) == poll_count
    page.reload()
    expect(page.locator(".run-progress code")).to_have_text(first)
    expect(page.get_by_role("heading", name="Résultats de l’expérience")).to_be_visible()
    results_url = f"**/api/experiments/{first}/results"

    def incomplete_results(route):
        response = route.fetch()
        payload = response.json()
        route.fulfill(response=response, json={**payload, "rows": [], "categories": [], "examples": []})

    page.route(results_url, incomplete_results)
    page.reload()
    expect(page.get_by_text("Aucune métrique pour cette expérience.")).to_be_visible()
    expect(page.get_by_text("Aucun résultat par catégorie", exact=False)).to_be_visible()
    expect(page.get_by_text("Aucun exemple de classement", exact=False)).to_be_visible()
    page.unroute(results_url, incomplete_results)
    page.reload()
    page.get_by_role("combobox", name=re.compile(r"^Représentation")).select_option("C")
    page.get_by_role("combobox", name=re.compile(r"^Distance")).select_option("manhattan")
    page.get_by_role("combobox", name=re.compile(r"^Valeurs de K")).select_option("5")
    page.get_by_label("Poids de fusion").fill("0.75")
    page.get_by_role("button", name="Lancer l’expérience").click()
    expect(page).not_to_have_url(f"{url}/experiments?run={first}")
    expect(page.get_by_role("heading", name="Résultats de l’expérience")).to_be_visible(timeout=120_000)
    page.get_by_label("Comparer avec une autre expérience").select_option(first)
    expect(page.get_by_role("heading", name="Comparaison des expériences")).to_be_visible()
    expect(page.get_by_role("rowheader", name=re.compile(r"Alpha.*Différent"))).to_be_visible()
    expect(page.get_by_role("region", name="Métriques comparées")).to_be_visible()
    expect(page.get_by_label("Configuration de l’expérience")).to_contain_text("0,75")

    def incompatible_corpus(route):
        response = route.fetch()
        jobs = response.json()
        for job in jobs:
            if job["id"] == first:
                job["dataset"]["fingerprint"] = "different"
        route.fulfill(response=response, json=jobs)

    history_url = re.compile(r"/api/experiments$")
    page.route(history_url, incompatible_corpus)
    page.reload()
    expect(page.get_by_text("La comparaison des scores exige deux exécutions", exact=False)).to_be_visible()
    expect(page.get_by_role("region", name="Métriques comparées")).to_have_count(0)
    page.unroute(history_url, incompatible_corpus)
    page.reload()
    failed_row = page.get_by_role("row").filter(has_text=interrupted[:8])
    failed_row.get_by_role("button", name="Ouvrir").click()
    expect(page.get_by_role("alert")).to_contain_text("arrêté avant la fin")
    page.once("dialog", lambda dialog: dialog.dismiss())
    failed_row.get_by_role("button", name="Supprimer").press("Enter")
    expect(failed_row).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    failed_row.get_by_role("button", name="Supprimer").press("Enter")
    expect(failed_row).to_have_count(0)
    page.get_by_role("link", name="Recherche", exact=True).click()
    page.get_by_label("Filtrer le corpus par nom").fill("apple-1.jpg")
    page.get_by_role("button", name=re.compile(r"apple-1\.jpg")).click()
    page.get_by_role("button", name="Afficher les étapes").click()
    analysis = page.get_by_role("region", name="Analyse de la silhouette")
    expect(analysis.get_by_role("img", name="Squelette")).to_be_visible()
    assert analysis.get_by_role("img").count() == 4
    page.get_by_role("button", name="Rechercher", exact=True).click()
    expect(page.locator(".result-card")).to_have_count(5)
    representation = page.get_by_role("combobox", name=re.compile(r"^Représentation"))
    representation.select_option("compare")
    page.get_by_role("button", name="Rechercher", exact=True).click()
    for name in ("A · Forme et contour", "B · Squelette", "C · Fusion"):
        expect(page.get_by_role("region", name=re.compile(f"^{name}")).locator(".result-card")).to_have_count(5)
    expect(page.get_by_text("Aussi classée", exact=False).first).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.set_viewport_size({"width": 1440, "height": 950})
    representation.select_option("C")
    page.get_by_role("button", name="Retirer l’image").click()
    upload = page.get_by_label("Parcourir les fichiers")
    upload.set_input_files({"name": "big.png", "mimeType": "image/png", "buffer": b"0" * (10 * 1024 * 1024 + 1)})
    expect(page.get_by_role("alert")).to_contain_text("10 Mio maximum")
    upload.set_input_files({"name": "broken.png", "mimeType": "image/png", "buffer": b"invalid image"})
    page.get_by_role("button", name="Rechercher", exact=True).click()
    expect(page.get_by_role("region", name="Résultats").get_by_role("alert")).to_be_visible()
    page.get_by_role("button", name="Retirer l’image").click()
    upload.set_input_files(ROOT / "experimental/dataset/Formes/apple-1.jpg")
    expect(page.get_by_role("complementary").get_by_role("img", name="apple-1.jpg")).to_be_visible()
    expect(analysis.get_by_role("img", name="Contour")).to_be_visible()
    expect(analysis.get_by_role("img")).to_have_count(4)
    page.get_by_role("combobox", name=re.compile(r"^Représentation")).select_option("B")
    page.get_by_role("combobox", name=re.compile(r"^Distance")).select_option("manhattan")
    page.get_by_role("combobox", name=re.compile(r"^Résultats")).select_option("10")
    page.get_by_role("button", name="Rechercher", exact=True).click()
    expect(page.locator(".result-card")).to_have_count(10)
    expect(page.get_by_role("region", name="Résultats")).to_contain_text("B · Manhattan")
    search_url = "**/api/search"
    page.route(search_url, lambda route: route.fulfill(json={
        "parameters": {"representation": "B", "metric": "manhattan", "k": 10}, "results": [],
    }))
    page.get_by_role("button", name="Rechercher", exact=True).press("Enter")
    expect(page.get_by_text("Aucun résultat pour cette requête.")).to_be_visible()
    page.unroute(search_url)
    page.route(search_url, lambda route: route.fulfill(status=503, json={"error": {"message": "API indisponible"}}))
    page.get_by_role("button", name="Rechercher", exact=True).press("Enter")
    expect(page.get_by_role("alert")).to_have_text("API indisponible")
    page.unroute(search_url)
    page.get_by_role("link", name="Évaluation", exact=True).click()
    expect(page.get_by_role("table")).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 844})
    for name in ("À propos", "Recherche", "Évaluation", "Expériences"):
        page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()
        expect(page.get_by_role("heading", level=1)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), name


def main():
    engine = sys.argv[1] if len(sys.argv) > 1 else "chrome"
    if engine not in {"chrome", "firefox"}:
        raise ValueError("Choose chrome or firefox")
    api_port, web_port = unused_port(), unused_port()
    url = f"http://127.0.0.1:{web_port}"
    api = f"http://127.0.0.1:{api_port}/api"
    with TemporaryDirectory() as storage:
        backend_command = [
            sys.executable, "-B", "-c",
            "import sys,uvicorn; from pathlib import Path; from app.backend.app.main import create_app; "
            "uvicorn.run(create_app(experiments_dir=Path(sys.argv[1])), port=int(sys.argv[2]))",
            storage, api_port,
        ]
        backend = subprocess.Popen(backend_command, cwd=ROOT, stdout=subprocess.DEVNULL)
        frontend = None
        try:
            wait_for(f"{api}/health", backend)
            with urlopen(Request(f"{api}/experiments", data=b'{"reextract": true}',
                                 headers={"Content-Type": "application/json"}), timeout=5) as response:
                interrupted = json.load(response)["id"]
            deadline = monotonic() + 10
            while monotonic() < deadline:
                with urlopen(f"{api}/experiments/{interrupted}/status", timeout=5) as response:
                    if json.load(response)["status"] == "running":
                        break
                sleep(.05)
            else:
                raise AssertionError("Run never started before restart")
            backend.kill()
            backend.wait(timeout=10)
            backend = subprocess.Popen(backend_command, cwd=ROOT, stdout=subprocess.DEVNULL)
            wait_for(f"{api}/health", backend)
            frontend = subprocess.Popen([
                "node", "--input-type=module", "-e",
                "import { preview } from 'vite'; await preview({configFile: false, preview: "
                "{host: '127.0.0.1', strictPort: true, port: Number(process.argv[1]), "
                "proxy: {'/api': 'http://127.0.0.1:' + process.argv[2]}}});",
                web_port, api_port,
            ], cwd=FRONTEND, stdout=subprocess.DEVNULL)
            wait_for(url, frontend)
            with sync_playwright() as playwright:
                browser = playwright.firefox.launch() if engine == "firefox" else playwright.chromium.launch(channel="chrome")
                print(f"Testing {engine} {browser.version}", flush=True)
                verify(browser.new_page(viewport={"width": 1440, "height": 950}), interrupted, url)
                browser.close()
            print(f"Search, Evaluation, Experiments and About checks passed in {engine}.")
        finally:
            for process in (frontend, backend):
                if process and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)


if __name__ == "__main__":
    main()
