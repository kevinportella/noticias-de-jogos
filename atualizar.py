"""Lê os feeds RSS, agrupa notícias repetidas e gera publico/index.html. Só biblioteca padrão."""
import html
import json
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).parent
DADOS = RAIZ / "noticias.json"
BRASILIA = ZoneInfo("America/Sao_Paulo")
GUARDAR = timedelta(days=5)
JANELA_REPETIDA = timedelta(hours=72)
JANELA_DESTAQUE = timedelta(hours=48)
MAX_NOTICIAS = 100
MAX_BYTES = 5_000_000

# nome: (feed, plataforma padrão). None: site que também fala de outros assuntos, só entra o que tem categoria de jogo.
# "Multiplataforma": só fala de jogos, e a plataforma sai do título ou das categorias.
FONTES = {
    "MeuPlayStation": ("https://meups.com.br/feed/", "PlayStation"),
    "PSX Brasil": ("https://psxbrasil.com.br/feed/", "PlayStation"),
    "PlayStation.Blog": ("https://blog.br.playstation.com/feed/", "PlayStation"),
    "Nintendo Blast": ("https://www.nintendoblast.com.br/feeds/posts/default?alt=rss", "Switch"),
    "Universo Nintendo": ("https://universonintendo.com/feed/", "Switch"),
    "Flow Games": ("https://flowgames.gg/feed/", None),
    "Adrenaline": ("https://www.adrenaline.com.br/feed/", None),
    "GameReporter": ("https://www.gamereporter.com.br/feed/", "Multiplataforma"),
    "IndieBrasilis": ("https://indiebrasilis.com.br/?feed=rss2", "Multiplataforma"),
    "Drops de Jogos": ("https://dropsdejogos.uai.com.br/categoria/noticias/indie/feed/", "Multiplataforma"),
    "Controles Voadores": ("https://www.controlesvoadores.com.br/blog-feed.xml", "Multiplataforma"),
    "Press Play Gaming": ("https://www.pressplaygaming.net/articles?format=rss", "Multiplataforma"),
    "Indústria de Jogos": ("https://www.industriadejogos.com.br/noticias/?idioma=pt", "Multiplataforma"),
}
RECOMPS = "https://recomplauncher.com"
RECOMPS_VISIVEIS = 5
PLATAFORMAS = {
    "Steam Deck": r"steam deck",
    "PlayStation": r"playstation|ps ?[456]\b|ps plus|state of play",
    "Switch": r"switch|nintendo",
    "PC": r"\bpc\b|steam\b|epic games|windows|geforce",
}
FORA = r"xbox|game pass|android|\bios\b|iphone|mobile|celular"
# Promoções, sorteios e anúncios de aparelhos: não são notícia de jogo. Jogo grátis continua entrando,
# e notícia de jogo que só cita um aparelho ("GTA VI vai exigir SSD") também.
ASSUNTO_FORA = (r"\bofertas?\b|\bpromoc(ao|oes)\b|\bdescontos?\b|\bcup(om|ons)\b|\bgift cards?\b|\bsorteios?\b|\bblack friday\b|\d% off\b"
                r"|\bmonitores\b|\b(monitor|notebook|teclado|mouse|headset)s? (gamer|sem fio|mecanico|optico)s?\b"
                r"|\bnov[oa]s? (placas? de video|processador(es)?|ssds?)\b|\bplacas?[- ]mae\b"
                # Sem "mouse": "Mouse: P.I. for Hire" é um jogo.
                r"|\b(lanca|anuncia|apresenta|revela)m? (uma? |os? |as? )?(notebook|teclado|monitor|headset|processador|ssd|placa de video)\b")
MARCAS = {
    "Vazamento": r"\bvaz(a|am|ou|aram|ad[oa]s?|amentos?)\b|\bleaks?\b",
    "Rumor": r"\brumor(es)?\b|\bsupost[oa]s?\b|\bsupostamente\b|\bteriam?\b|\bestariam?\b",
    "Recomp": r"\brecomp\b|\brecompila",
    "Bloomberg": r"\bbloomberg\b",
}
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()

VAZIAS = set("""a o as os um uma de do da dos das em no na nos nas e ou que com para por pelo pela ao aos se sua seu
seus suas mais ja nao ser sera foi tem ter esta este isso como sobre ate apos entre novo nova novos novas veja confira
diz the of and""".split())
# Aparecem em muitos títulos: contam pouco para dizer que duas notícias são a mesma.
COMUNS = set("""jogo jogos game games playstation ps4 ps5 nintendo switch pc steam xbox sony anunciado anuncia chega
ganha recebe traz lancado lancamento trailer data gratis lista todos dia ano janeiro fevereiro marco abril maio junho
julho agosto setembro outubro novembro dezembro hoje feliz milhoes copias lancamentos vendidas vendido marca oferta ofertas
promocao menos r celebra celebrar chegada recompensa recompensas especial especiais atualizacao revela pode rumor tera
resgate conta store epic versao oficial brasil indie indies brasileiro brasileiros brasileira brasileiras br 2026 2027 2028 1 2 3 4 5 6 7 8 9 10""".split())
ROMANOS = {"ii": "2", "iii": "3", "iv": "4", "vi": "6", "vii": "7", "viii": "8"}


def limpo(texto):
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def texto_puro(marcado):
    sem_tags = re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", " ", marcado or "", flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(sem_tags)).strip()


def resumo_de(descricao, titulo):
    t = texto_puro(descricao)
    t = re.sub(r"^MeuPlayStation \| .{0,60}?no Brasil\s*", "", t)  # assinatura que o site põe em todo trecho
    t = re.split(r"\b(?:O post|O conteúdo|The post)\b.{0,300}?\b(?:apareceu primeiro|appeared first)\b", t)[0]
    t = re.sub(r"(Continue lendo|Leia mais|Continue reading).{0,5}$|\[(…|\.\.\.|&hellip;)\]$", "", t).strip()
    if t.startswith("O texto abaixo foi publicado") or limpo(t) == limpo(titulo):
        return ""
    return t if len(t) <= 220 else t[:220].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


def fora_do_assunto(titulo):
    return re.search(ASSUNTO_FORA, limpo(titulo)) is not None


def plataforma_de(titulo, categorias, padrao):
    """Plataforma da notícia, ou None quando é só de Xbox ou celular."""
    t = limpo(titulo)
    achados = {p: m.start() for p, r in PLATAFORMAS.items() if (m := re.search(r, t))}
    if "Steam Deck" in achados:
        return "Steam Deck"
    if achados:
        return min(achados, key=achados.get)
    if re.search(FORA, t):
        return None
    c = limpo(" | ".join(categorias))
    if padrao not in (None, "Multiplataforma"):
        so_celular = re.search(FORA, c) and not any(re.search(r, c) for r in PLATAFORMAS.values())
        return None if so_celular else padrao
    nas_categorias = [p for p, r in PLATAFORMAS.items() if re.search(r, c)]
    if len(nas_categorias) == 1:
        return nas_categorias[0]
    if not nas_categorias and re.search(FORA, c):
        return None
    return "Multiplataforma"


def marcas_de(titulo, resumo, corpo):
    curto, longo = limpo(f"{titulo} {resumo}"), limpo(corpo)
    marcas = [m for m, r in MARCAS.items() if re.search(r, curto)]
    # No corpo, só termos que não geram engano; "teria" aparece em qualquer texto longo.
    if "Recomp" not in marcas and len(re.findall(MARCAS["Recomp"], longo)) >= 2:
        marcas.append("Recomp")
    if "Bloomberg" not in marcas and re.search(MARCAS["Bloomberg"], longo):
        marcas.append("Bloomberg")
    return marcas


def ler_feed(xml, fonte, padrao, agora):
    noticias = []
    for item in ET.fromstring(xml).iter("item"):
        titulo = texto_puro(item.findtext("title"))
        url = (item.findtext("link") or "").strip()
        categorias = [c.text or "" for c in item.findall("category")]
        if not titulo or not re.match(r"https?://", url) or fora_do_assunto(titulo):
            continue
        if padrao is None and not any(re.search(r"\bgames?\b|\bjogos?\b", limpo(c)) for c in categorias):
            continue  # Adrenaline e Flow Games também publicam tecnologia e outros assuntos
        try:
            data = parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        plataforma = plataforma_de(titulo, categorias, padrao)
        if plataforma is None or data < agora - GUARDAR:
            continue
        corpo = texto_puro(item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded"))
        resumo = resumo_de(item.findtext("description"), titulo)
        noticias.append({
            "fonte": fonte, "titulo": titulo, "url": url, "data": min(data, agora).isoformat(),
            "visto": agora.isoformat(), "resumo": resumo, "plataforma": plataforma,
            "marcas": marcas_de(titulo, resumo, corpo),
        })
    return noticias


def lista_para_rss(pagina):
    """A Indústria de Jogos não tem feed: monta um com título, link e dia da lista pública de notícias."""
    lidos = {limpo(f).replace(" ", "") for f in FONTES}
    itens = []
    for link, titulo, veiculo, dia in re.findall(
            r'<a href="(/noticias/[^"]+)" class="sg-card-row-alvo".*?class="sg-card-row-name">(.*?)</div>'
            r'\s*<div class="sg-card-row-sub">\s*(.*?)\s*·\s*(\d\d/\d\d/\d{4})\s*</div>', pagina, flags=re.S):
        if limpo(texto_puro(veiculo)).replace(" ", "") in lidos:
            continue  # a lista cita outros sites; o que já lemos direto não conta duas vezes
        data = format_datetime(datetime.strptime(dia, "%d/%m/%Y").replace(tzinfo=BRASILIA))
        itens.append(f"<item><title>{html.escape(texto_puro(titulo))}</title><pubDate>{data}</pubDate>"
                     f"<link>https://www.industriadejogos.com.br{link}</link></item>")
    if not itens:
        raise ValueError("a lista de notícias mudou de formato ou está vazia")
    return f"<rss><channel>{''.join(itens)}</channel></rss>"


def baixar(url):
    pedido = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; noticias-de-jogos; leitor de RSS)",
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.5"})
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        corpo = resposta.read(MAX_BYTES + 1)
    if len(corpo) > MAX_BYTES:
        raise ValueError("feed grande demais")
    return corpo


def ler_recomps(feed, lista):
    """Recomps novos e atualizados do Recomp Launcher. O feed não diz qual é o jogo original; a lista completa diz."""
    originais = {u: html.unescape(o) for u, o in re.findall(r'<a href="(/game/[^"]+)">[^<]*</a> — ([^<]+)</li>', lista)}
    novos, atualizados = [], []
    for item in ET.fromstring(feed).iter("item"):
        tipo, _, nome = texto_puro(item.findtext("title")).partition(": ")
        url = (item.findtext("link") or "").strip()
        if tipo not in ("New", "Updated") or not url.startswith(RECOMPS + "/game/") or re.search(r"android|\bios\b", limpo(nome)):
            continue
        try:
            data = parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError):
            continue
        guid = (item.findtext("guid") or "").split(":", 2)  # upd:jogo:versão
        versao = guid[2] if guid[0] == "upd" and len(guid) == 3 else ""
        nome = nome.removesuffix(versao).strip()
        original = originais.get(url.removeprefix(RECOMPS), "")
        if limpo(original) in limpo(nome):
            original = ""
        (atualizados if tipo == "Updated" else novos).append({
            "nome": nome, "url": url, "versao": versao, "original": original, "data": data})
    return novos, atualizados


def secao_recomps(novos, atualizados):
    e = html.escape

    def linha(r):
        d = datetime.fromisoformat(r["data"]).astimezone(BRASILIA)
        dia = f'<time datetime="{e(r["data"])}">{d.day}{"º" if d.day == 1 else ""} de {MESES[d.month - 1]}</time>'
        partes = [dia, r["versao"] and f'versão {e(r["versao"])}', r["original"] and f'baseado em {e(r["original"])}']
        return (f'<li><a href="{e(r["url"])}" target="_blank" rel="noopener">{e(r["nome"])}</a>'
                f'<span>{", ".join(p for p in partes if p)}</span></li>')

    def coluna(titulo, itens):
        if not itens:
            return ""
        linhas = [linha(r) for r in itens]
        mais = linhas[RECOMPS_VISIVEIS:]
        resto = f'<details><summary>Ver mais {len(mais)}</summary><ul>{"".join(mais)}</ul></details>' if mais else ""
        return f'<div><h3>{titulo}</h3><ul>{"".join(linhas[:RECOMPS_VISIVEIS])}</ul>{resto}</div>'

    if not novos and not atualizados:
        return ""
    return f'''<section class="recomps" aria-labelledby="recomps">
<h2 id="recomps">Recomps</h2>
<p>Jogos que fãs refizeram para rodar direto no PC. Lista do <a href="{RECOMPS}/all" target="_blank" rel="noopener">Recomp Launcher</a>.</p>
<div class="colunas">{coluna("Novos", novos)}{coluna("Atualizados", atualizados)}</div>
</section>'''


def palavras(titulo):
    """Peso de cada palavra do título e quais são nomes próprios (escritas com maiúscula)."""
    t = re.sub(r"playstation plus|ps plus", "Pplus", titulo, flags=re.I)
    t = re.sub(r"playstation (\d)", r"PS\1", t, flags=re.I)
    t = re.sub(r"de graça", "grátis", t, flags=re.I)
    pesos, nomes = {}, set()
    for original in re.findall(r"\w+", t):
        p = limpo(original)
        p = ROMANOS.get(p, p)
        if p in VAZIAS:
            continue
        chave = p if p in COMUNS else p[:5]
        pesos[chave] = 0.3 if p in COMUNS else 1.0
        if chave == p[:5] and p not in COMUNS and original[0].isupper():
            nomes.add(chave)
    return pesos, nomes


def mesma_noticia(a, b):
    """Dividem um nome próprio e boa parte do peso do título mais curto."""
    (pa, na), (pb, nb) = a, b
    iguais = pa.keys() & pb.keys()
    if "pplus" in iguais and any(limpo(m) in iguais for m in MESES):
        return True  # a lista mensal da PS Plus sai em todos os sites com títulos bem diferentes
    if not na & nb:
        return False
    return sum(pa[p] for p in iguais) >= 0.4 * min(sum(pa.values()), sum(pb.values()))


def agrupar(noticias):
    grupos = []
    for n in sorted(noticias, key=lambda n: n["data"]):
        p, data = palavras(n["titulo"]), datetime.fromisoformat(n["data"])
        for g in grupos:
            if data - g["inicio"] <= JANELA_REPETIDA and any(mesma_noticia(p, q) for q in g["palavras"]):
                g["itens"].append(n)
                g["palavras"].append(p)
                break
        else:
            grupos.append({"itens": [n], "palavras": [p], "inicio": data})
    prontos = []
    for g in grupos:
        itens = g["itens"][::-1]  # mais recente primeiro
        por_site = list({n["fonte"]: n for n in g["itens"]}.values())[::-1]
        principal = itens[0]
        prontos.append({
            **principal, "sites": por_site,
            "resumo": next((n["resumo"] for n in itens if n["resumo"]), ""),
            "marcas": [m for m in MARCAS if any(m in n["marcas"] for n in itens)],
            "visto": min(n["visto"] for n in itens),
        })
    return sorted(prontos, key=lambda g: g["data"], reverse=True)


def quando(iso):
    d = datetime.fromisoformat(iso).astimezone(BRASILIA)
    hora = f" às {d:%Hh%M}" if d.hour or d.minute else ""  # meia-noite em ponto: o site só informa o dia
    return f"{d.day}{'º' if d.day == 1 else ''} de {MESES[d.month - 1]}{hora}"


def artigo(g, destaque=False):
    e = html.escape
    n = len(g["sites"])
    tamanho = "destaque" if destaque else f"t{min(n, 5)}"
    marcas = "".join(f'<span class="marca">{e(m)}</span>' for m in g["marcas"])
    resumo = f'<p class="resumo">{e(g["resumo"])}</p>' if g["resumo"] else ""
    classe = limpo(g["plataforma"]).replace(" ", "-")
    sites = ""
    if n > 1:
        links = " ".join(f'<a class="site" href="{e(s["url"])}" target="_blank" rel="noopener">{e(s["fonte"])}</a>'
                         for s in g["sites"])
        sites = f'<p class="sites">Em {n} sites: {links}</p>'
    fonte = f', {e(g["fonte"])}' if n == 1 else ""
    return f'''<article data-visto="{e(g["visto"])}">
<h2 class="{tamanho}"><a class="abrir" href="{e(g["url"])}" target="_blank" rel="noopener">{e(g["titulo"])}</a></h2>
{resumo}
<p class="dados"><span class="nova" hidden>Nova</span><b class="{classe}">{e(g["plataforma"])}</b> {marcas}<time datetime="{e(g["data"])}">{quando(g["data"])}</time>{fonte}</p>
{sites}
</article>'''


def pagina(grupos, agora, recomps=""):
    recentes = [g for g in grupos if agora - datetime.fromisoformat(g["data"]) <= JANELA_DESTAQUE] or grupos
    destaque = max(recentes, key=lambda g: (len(g["sites"]), g["data"]))
    resto = [g for g in grupos if g is not destaque][:MAX_NOTICIAS - 1]
    atualizado = f'<time datetime="{agora.isoformat()}">{quando(agora.isoformat())}</time>'
    corpo = "\n".join([artigo(destaque, True), recomps, *map(artigo, resto)])
    return (RAIZ / "modelo.html").read_text("utf-8").replace("{{atualizado}}", atualizado).replace("{{noticias}}", corpo)


def main():
    agora = datetime.now(timezone.utc).replace(microsecond=0)
    salvas = json.loads(DADOS.read_text("utf-8")) if DADOS.exists() else []
    por_url = {n["url"]: n for n in salvas
               if datetime.fromisoformat(n["data"]) >= agora - GUARDAR and not fora_do_assunto(n["titulo"])}
    funcionaram = 0
    for fonte, (url, padrao) in FONTES.items():
        try:
            corpo = baixar(url)
            if fonte == "Indústria de Jogos":
                corpo = lista_para_rss(corpo.decode("utf-8", "replace"))
            lidas = ler_feed(corpo, fonte, padrao, agora)
        except Exception as erro:  # um site fora do ar não pode derrubar os outros
            print(f"::warning::{fonte}: {type(erro).__name__}: {erro}")
            continue
        funcionaram += 1
        print(f"{fonte}: {len(lidas)} notícias")
        for n in lidas:
            n["visto"] = por_url.get(n["url"], n)["visto"]
            por_url[n["url"]] = n
    if not funcionaram or not por_url:
        sys.exit("Nenhum feed respondeu; a página no ar fica como está.")
    noticias = sorted(por_url.values(), key=lambda n: (n["data"], n["url"]), reverse=True)
    DADOS.write_text(json.dumps(noticias, ensure_ascii=False, indent=1) + "\n", "utf-8")
    try:
        novos, atualizados = ler_recomps(baixar(f"{RECOMPS}/feed.xml"), baixar(f"{RECOMPS}/all").decode("utf-8", "replace"))
        print(f"Recomps: {len(novos)} novos, {len(atualizados)} atualizados")
        recomps = secao_recomps(novos, atualizados)
    except Exception as erro:  # shortcut: sem resposta, a seção some até a próxima rodada; guardar os dados se isso for comum
        print(f"::warning::Recomps: {type(erro).__name__}: {erro}")
        recomps = ""
    (RAIZ / "publico" / "index.html").write_text(pagina(agrupar(noticias), agora, recomps), "utf-8")


if __name__ == "__main__":
    main()
