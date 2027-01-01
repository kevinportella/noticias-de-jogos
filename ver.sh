cat > /tmp/sondar.py <<'P'
import re,sys,html
sys.path.insert(0,'.')
from testar_feeds import baixar, permitido
I="https://www.industriadejogos.com.br"; G="https://www.gamefoxhub.com.br"
print("== ROBOTS"); print("\n".join(l for l in baixar(I+"/robots.txt").decode().splitlines() if l.strip() and not l.startswith("#")))
for u in (I+"/termos",G+"/termos-de-uso"):
    print("== TERMOS",u,permitido(u)); t=baixar(u).decode("utf-8","replace"); t=re.sub(r'<(script|style|svg|head|nav)\b.*?</\1>','',t,flags=re.S); t=re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',t))); print(t[:9000])
u=I+"/noticias/?idioma=pt"; print("== LISTA",permitido(u)); t=baixar(u).decode("utf-8","replace")
i=t.find("idioma=en"); c=re.sub(r'<(script|style|svg)\b.*?</\1>','',t[i:],flags=re.S); c=re.sub(r'\s+',' ',c); k=c.find('<article'); print(k, c[max(k,2500):max(k,2500)+7000])
P
python3 /tmp/sondar.py
