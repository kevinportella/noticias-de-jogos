python3 - <<'P'
import sys; sys.path.insert(0,'.')
from testar_feeds import baixar,permitido
import re
b=baixar("https://recomplauncher.com/all").decode(); print("== (",len(b))
i=b.find("zelda64recomp"); print(b[i-1500:i+1500]); print("N",b.count('href="/game/'),b.count('recomplauncher.com/game/'))
for s in ("holmcross","psypher","sotc-port","larecomp"):
    i=b.find("/game/"+s); print(s, b[i-60:i+300] if i>0 else "AUSENTE")
w=baixar("https://recomplauncher.com/whats-new").decode(); print(len(w), "TERMS", re.findall(r'href="([^"]*(?:term|privacy|legal|about)[^"]*)"',b+w))
print("FEEDTOTAL"); f=baixar("https://recomplauncher.com/feed.xml").decode(); print(re.findall(r"<category>(.*?)</category>",f).count("New"), set(re.findall(r"<category>(.*?)</category>",f)))
print("\n".join(re.findall(r"<title>((?!New:).*?)</title>",f)[:60]))
print([x[:700] for x in re.findall(r"<item>(?:(?!</item>).)*?<category>(?!New)(?:(?!</item>).)*</item>",f,re.S)[:3]])
P
