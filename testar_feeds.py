"""Temporário: testa feeds candidatos, respeitando o robots.txt de cada site."""
import re, urllib.request, urllib.error, urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit

UA = "noticias-de-jogos/1.0 (+https://github.com/kevinportella/noticias-de-jogos)"
SITES = {
    "Press Play Gaming": ["https://www.pressplaygaming.net/", "https://www.pressplaygaming.net/articles?format=rss"],
    "Drops de Jogos (indie)": ["https://dropsdejogos.uai.com.br/", "https://dropsdejogos.uai.com.br/categoria/noticias/indie/feed/"],
    "Drops de Jogos": ["https://dropsdejogos.uai.com.br/", "https://dropsdejogos.uai.com.br/feed/"],
    "IndieBrasilis": ["https://indiebrasilis.com.br/", "https://indiebrasilis.com.br/feed/"],
    "Indústria de Jogos": ["https://www.industriadejogos.com.br/noticias/", "https://www.industriadejogos.com.br/feed/"],
    "Game Fox Hub": ["https://www.gamefoxhub.com.br/", "https://www.gamefoxhub.com.br/feed/"],
    "GameReporter": ["https://www.gamereporter.com.br/", "https://www.gamereporter.com.br/feed/"],
    "PetitGame": ["https://petitgame.com/", "https://petitgame.com/feed/"],
    "GameBlast": ["https://www.gameblast.com.br/", "https://www.gameblast.com.br/feeds/posts/default?alt=rss"],
    "GameBlast (indie)": ["https://www.gameblast.com.br/", "https://www.gameblast.com.br/feeds/posts/default/-/Indie?alt=rss"],
    "Arkade": ["https://arkade.com.br/", "https://arkade.com.br/feed/"],
    "Jogazera": ["https://jogazera.com.br/", "https://jogazera.com.br/feed/"],
    "Última Ficha": ["https://ultimaficha.com.br/", "https://ultimaficha.com.br/feed/"],
    "Controles Voadores": ["https://controlesvoadores.com.br/", "https://controlesvoadores.com.br/feed/"],
    "Showmetech (indie)": ["https://www.showmetech.com.br/", "https://www.showmetech.com.br/tag/indie/feed/"],
    "Hardware.com.br (indie)": ["https://www.hardware.com.br/", "https://www.hardware.com.br/sobre/jogos-indie/feed/"],
}

def baixar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
        return r.read(5_000_000)

def permitido(url):
    p = urlsplit(url)
    try:
        linhas = baixar(f"{p.scheme}://{p.netloc}/robots.txt").decode("utf-8", "replace").splitlines()
    except urllib.error.HTTPError as e:
        return e.code in (404, 410), f"robots HTTP {e.code}"
    r = urllib.robotparser.RobotFileParser()
    r.parse(linhas)
    return r.can_fetch(UA, url), "robots lido"

def mostrar(nome, url):
    ok, motivo = permitido(url)
    if not ok:
        print("  BLOQUEADO", motivo, url); return True
    itens = list(ET.fromstring(baixar(url)).iter("item"))
    agora, datas = datetime.now(timezone.utc), []
    for i in itens:
        try: datas.append(parsedate_to_datetime(i.findtext("pubDate")).astimezone(timezone.utc))
        except (TypeError, ValueError): pass
    n = lambda d: sum((agora - x).days < d for x in datas)
    print(f"  FEED OK {url} | {motivo} | itens {len(itens)} | 5d {n(5)} | 30d {n(30)} | {min(datas):%d/%m/%Y} a {max(datas):%d/%m/%Y}" if datas else f"  FEED SEM DATAS {url} {len(itens)}")
    for i in itens[:8]:
        print("   -", (i.findtext("pubDate") or "")[:16], "|", (i.findtext("title") or "").strip()[:110], "|", ", ".join(c.text or "" for c in i.findall("category"))[:80], "| resumo" if i.findtext("description") else "| sem resumo")
    return True

for nome, (inicio, feed) in (SITES.items() if __name__ == "__main__" else ()):
    print("==", nome)
    try:
        mostrar(nome, feed); continue
    except Exception as e:
        print("  falhou", feed, type(e).__name__, str(e)[:120])
    try:
        ok, motivo = permitido(inicio)
        if not ok: print("  BLOQUEADO", motivo, inicio); continue
        pagina = baixar(inicio).decode("utf-8", "replace")
        achados = [urljoin(inicio, m) for t in re.findall(r"<link[^>]+>", pagina) if re.search(r"(rss|atom)\+xml", t) for m in re.findall(r'href=["\']([^"\']+)', t)]
        print("  feeds anunciados:", achados[:4])
        for a in achados[:1]: mostrar(nome, a)
    except Exception as e:
        print("  falhou", type(e).__name__, str(e)[:120])
