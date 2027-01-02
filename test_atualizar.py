import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import patch

import atualizar as a

AGORA = datetime(2027, 1, 1, 18, tzinfo=timezone.utc)


def feed(titulo, link="https://x.com/1", desc="Resumo.", cats=("Games",), corpo="", data="Fri, 01 Jan 2027 12:00:00 +0000"):
    e = a.html.escape
    c = "".join(f"<category>{e(x)}</category>" for x in cats)
    return (f'<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item><title>{e(titulo)}</title>'
            f"<link>{e(link)}</link><pubDate>{data}</pubDate>{c}<description>{e(desc)}</description>"
            f"<content:encoded>{e(corpo)}</content:encoded></item></channel></rss>").encode()


def noticia(titulo, fonte, hora=12):
    return {**a.ler_feed(feed(titulo, f"https://x.com/{fonte}/{hash(titulo)}", data=f"Fri, 01 Jan 2027 {hora}:00:00 +0000"),
                         fonte, "PlayStation", AGORA)[0]}


class Teste(unittest.TestCase):
    def grupos(self, *titulos):
        return len(a.agrupar([noticia(t, f"site{i}") for i, t in enumerate(titulos)]))

    def test_junta_a_mesma_noticia(self):
        self.assertEqual(1, self.grupos(
            "PlayStation Plus de janeiro recebe Ghost of Yotei: Legends e mais 3 jogos; veja lista",
            "PS Plus Janeiro de 2027: Sony começa o ano com 4 jogos!",
            "PS Plus de janeiro inclui Ghost of Yōtei Legends, Kena e mais dois jogos",
            "PS Plus Essential Janeiro de 2027: anúncio oficial dos jogos"))
        self.assertEqual(1, self.grupos(
            "Sony atualiza política de privacidade do PlayStation para treinar IA com dados pessoais dos usuários",
            "Novo termo do PS5 permite Sony coletar dados para treinar IA",
            "PlayStation poderá usar dados de jogadores para treinar IA",
            "PlayStation treina IA com dados de jogadores, empresa avisa em e-mails",
            "Política de privacidade atualizada do PlayStation 5 permite dados pessoais para treinamento de IA"))
        self.assertEqual(1, self.grupos(
            "Killzone 3 ganha port não oficial para PC feito por fã",
            "Exclusivo do PS3, Killzone 3 ganha versão não oficial para PC com suporte a 120 FPS"))
        self.assertEqual(1, self.grupos(
            "Feliz ano novo! Payday 3 está grátis na Epic Games Store",
            "Jogo PAYDAY 3 de graça hoje – resgate em sua conta!"))
        self.assertEqual(1, self.grupos(
            "Alan Wake 3? Diretor da Remedy dá pistas sobre novo jogo da franquia",
            "Remedy praticamente confirma um novo Alan Wake em entrevista"))

    def test_nao_junta_noticias_diferentes(self):
        titulos = ["Ithaca é anunciado para Nintendo Switch 2", "HellHeart Breaker é anunciado para Nintendo Switch",
                   "Brave Eduardo é anunciado para Nintendo Switch", "Titan Quest II chega ao PS5 em janeiro de 2027",
                   "Forza Horizon 6 chega ao PS5 em janeiro de 2027", "GTA VI já teria vendido mais de 65 milhões de cópias",
                   "Meccha Chameleon ultrapassa a marca de 22 milhões de cópias vendidas",
                   "Jogadores descobrem pistas de possíveis expansões de GTA VI",
                   "Pokémon TCG Live terá recompensas especiais para celebrar a chegada de 2027",
                   "Marvel Rivals celebra chegada de 2027 com novas skins e recompensa exclusiva",
                   "Lançamentos de jogos em janeiro de 2027 – veja lista!",
                   "Lançamentos digitais até 06/Jan | Arcade Archives KUNG-FU TAIKUN é o destaque dos próximos dias",
                   "Melhores Jogos de 2026 – PSX Brasil",
                   "Brasilcore: 5 jogos que transformam a cultura brasileira em videogame em 2026",
                   "Danganronpa 2×2 será lançado para Switch 2 e Switch em janeiro de 2027"]
        self.assertEqual(len(titulos), self.grupos(*titulos))

    def test_plataforma(self):
        p = a.plataforma_de
        self.assertEqual("Steam Deck", p("Valve revela os mais jogados no Steam Deck", [], None))
        self.assertEqual("PC", p("Killzone 3 ganha port para PC", [], "PlayStation"))
        self.assertEqual("Multiplataforma", p("Novo trailer", ["Nintendo", "PC Games"], None))
        self.assertIsNone(p("Game Pass recebe 5 jogos", ["Xbox"], None))
        self.assertIsNone(p("Novo jogo para Android", ["Games"], None))
        self.assertIsNone(p("Pokémon Masters EX recebe nova dupla", ["Mobile", "Pokémon"], "Switch"))
        self.assertEqual("Switch", p("Pokémon Champions celebra", ["Mobile", "Switch"], "Switch"))

    def test_tira_promocoes_sorteios_e_aparelhos(self):
        for t in ["Ofertas da Steam: veja 15 jogos por menos de R$ 60", "Feliz 2027! Sorteios de jogos nesta notícia!",
                  "Gift Cards Nintendo e Xbox em oferta na Nuuvem com cupom limitado",
                  "Samsung apresenta monitores gamer gigantes de até 57 polegadas",
                  "Black Friday chega à PS Store", "Novo mouse gamer da Logitech",
                  "ASUS anuncia placa-mãe para Ryzen", "Asus lança notebook com RTX 4090", "NVIDIA anuncia uma nova placa de vídeo GeForce RTX 5070"]:
            self.assertEqual([], a.ler_feed(feed(t), "x", "PC", AGORA), t)
        for t in ["Payday 3 está grátis na Epic Games Store", "Mouse: P.I. for Hire chega ao PS5", "Estúdio lança Mouse: P.I. for Hire no PC", "Fortnite ganha suporte a teclado no Switch", "GTA VI no PC vai exigir SSD e 16 GB de RAM",
                  "Requisitos de Until Dawn 2: placa de vídeo recomendada é a RTX 4070", "Diablo IV ganha suporte a monitor ultrawide no PS5",
                  "Brasileiro transforma hub USB-C em dock do Switch 2"]:
            self.assertEqual(1, len(a.ler_feed(feed(t), "x", "PC", AGORA)), t)

    def test_sites_indie_usam_as_categorias(self):
        p = a.plataforma_de
        self.assertEqual("PC", p("Rally Pop abre beta", ["Indie", "PC"], "Multiplataforma"))
        self.assertEqual("Multiplataforma", p("A Mata Cobra", ["Indie News"], "Multiplataforma"))
        self.assertIsNone(p("Crown Crawler chega em português", ["Indie", "Mobile"], "Multiplataforma"))

    def test_lista_da_industria_de_jogos(self):
        linha = ('<a href="/noticias/{0}/" class="sg-card-row-alvo" title="x"> <div class="sg-card-row-name">{1}</div> '
                 '<div class="sg-card-row-sub"> {2} · 31/12/2026 </div> </a>')
        pagina = linha.format("a", "Capote &amp; Cia", "Jornal dos Jogos") + linha.format("b", "Outra", "Indie Brasilis")
        lidas = a.ler_feed(a.lista_para_rss(pagina), "Indústria de Jogos", "Multiplataforma", AGORA)
        self.assertEqual([("Capote & Cia", "https://www.industriadejogos.com.br/noticias/a/", "2026-12-31T03:00:00+00:00")],
                         [(n["titulo"], n["url"], n["data"]) for n in lidas])
        self.assertEqual("31 de dezembro", a.quando(lidas[0]["data"]))  # sem hora inventada
        with self.assertRaises(ValueError):
            a.lista_para_rss("<html></html>")

    def test_recomps(self):
        item = ("<item><title>{0}</title><link>https://recomplauncher.com/game/{1}</link><guid>{2}</guid>"
                "<pubDate>Fri, 01 Jan 2027 12:00:00 +0000</pubDate></item>")
        f = "<rss><channel>" + item.format("New: Holmcross", "holmcross", "new:holmcross:live") + item.format(
            "Updated: Metroid Dread Recomp 0.8.1", "dread", "upd:dread:0.8.1") + item.format(
            "New: PlutoAndroid", "pluto", "new:pluto:live") + "</channel></rss>"
        lista = '<li><a href="/game/holmcross">Holmcross</a> — Wild &lt;Arms&gt;</li><li><a href="/game/dread">X</a> — Metroid Dread</li>'
        novos, atualizados = a.ler_recomps(f, lista)
        self.assertEqual([("Holmcross", "Wild <Arms>")], [(r["nome"], r["original"]) for r in novos])
        self.assertEqual([("Metroid Dread Recomp", "0.8.1", "")], [(r["nome"], r["versao"], r["original"]) for r in atualizados])
        ruins = ("<rss><item><title>New: Sem data</title><link>https://recomplauncher.com/game/a</link></item>"
                 + item.format("Updated: Sem versão", "b", "https://recomplauncher.com/game/b") + "</rss>")
        self.assertEqual(([], [("Sem versão", "")]), (lambda n, u: (n, [(r["nome"], r["versao"]) for r in u]))(*a.ler_recomps(ruins, "")))
        saida = a.secao_recomps(novos, atualizados)
        self.assertIn("baseado em Wild &lt;Arms&gt;", saida)
        self.assertEqual("", a.secao_recomps([], []))

    def test_marcas(self):
        self.assertEqual(["Rumor"], a.marcas_de("GTA VI já teria vendido 65 milhões", "", ""))
        self.assertEqual(["Vazamento", "Bloomberg"], a.marcas_de("KOTOR quase saiu do TGA após vazamento", "", "Segundo a Bloomberg"))
        self.assertEqual(["Recomp"], a.marcas_de("Killzone 3 no PC", "", "usa recompilação estática; recompilar o código"))

    def test_resumo_e_filtros(self):
        d = '<p>Um texto.</p><p>O post <a href="x">Y</a> apareceu primeiro em Z.</p>'
        self.assertEqual("Um texto.", a.resumo_de(d, "T"))
        self.assertEqual([], a.ler_feed(feed("Placa nova", cats=["Hardware"]), "Adrenaline", None, AGORA))
        self.assertEqual([], a.ler_feed(feed("Golpe", link="javascript:alert(1)"), "x", "Switch", AGORA))

    def test_pagina_escapa_html_e_destaca_mais_sites(self):
        ns = [noticia("<script>alert(1)</script> jogo novo", "s1", 17), noticia("Zelda Aurora revelado hoje", "s2", 11),
              noticia("Zelda Aurora revelado em evento", "s3", 10)]
        saida = a.pagina(a.agrupar(ns), AGORA)
        self.assertNotIn("<script>alert", saida)
        self.assertRegex(saida, r'class="destaque"><a[^>]+>Zelda Aurora')
        self.assertIn("Em 2 sites", saida)

    def test_site_fora_do_ar_nao_derruba_os_outros(self):
        def baixar(url):
            if url != "https://ok":
                raise OSError("fora do ar")
            return feed("Zelda Aurora revelado", data=format_datetime(datetime.now(timezone.utc)))

        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            (raiz / "publico").mkdir()
            shutil.copy(a.RAIZ / "modelo.html", raiz)
            fontes = {"Fora": ("https://fora", "PC"), "Ok": ("https://ok", "PC")}
            with patch.multiple(a, RAIZ=raiz, DADOS=raiz / "noticias.json", FONTES=fontes, baixar=baixar), patch("builtins.print"):
                a.main()
                self.assertIn("Zelda Aurora", (raiz / "publico" / "index.html").read_text("utf-8"))
                del fontes["Ok"]
                (raiz / "noticias.json").unlink()
                with self.assertRaises(SystemExit):  # nenhum respondeu: não publica página vazia
                    a.main()


if __name__ == "__main__":
    unittest.main()
