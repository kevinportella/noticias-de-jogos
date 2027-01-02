# Notícias de jogos

Site que junta notícias de PC, Steam Deck, PlayStation e Nintendo Switch, em português.

Duas vezes por hora, o GitHub Actions roda `atualizar.py`, que lê os feeds RSS de 13 sites (em um deles, a lista pública de notícias), junta as notícias repetidas e publica a página no GitHub Pages. A seção Recomps vem do feed do Recomp Launcher. Não usa IA.

- Mudar os sites: edite `FONTES` em `atualizar.py`.
- Mudar o visual: edite `modelo.html`.
- Testar: `python3 -m unittest` e `python3 atualizar.py`, depois abra `publico/index.html`.
