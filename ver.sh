python3 - <<'P'
import sys; sys.path.insert(0,'.')
from testar_feeds import baixar,permitido
import re,xml.etree.ElementTree as ET
u="https://recomplauncher.com/feed.xml"; print("==",permitido(u)); b=baixar(u).decode(); print(len(b)); print(b[:5000])
r=ET.fromstring(b); its=list(r.iter("item")) or [x for x in r.iter() if x.tag.endswith("entry")]; print("ITENS",len(its))
for i in its: print("|".join(re.sub(r"\s+"," ",(c.text or c.get("href") or ""))[:160] for c in i))
P
