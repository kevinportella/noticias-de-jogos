f=$(mktemp -d)
cat > /tmp/sondar.py <<'P'
import re,sys
sys.path.insert(0,'.')
from testar_feeds import baixar, permitido
for base, pgs in {"https://www.gamefoxhub.com.br":["/","/indies","/noticias","/sitemap.xml"],"https://www.industriadejogos.com.br":["/noticias/","/sitemap.xml","/sitemap-news.xml","/rss.xml"]}.items():
    try: print("== ROBOTS",base,"\n",baixar(base+"/robots.txt").decode()[:900])
    except Exception as e: print("robots",base,e)
    for p in pgs:
        try:
            ok,m=permitido(base+p); print("--",base+p,ok,m)
            if not ok: continue
            t=baixar(base+p).decode("utf-8","replace"); print("tam",len(t))
            if p.endswith("xml"): print(t[:1500]); continue
            print("JSONLD",[x[:700] for x in re.findall(r'<script[^>]+ld\+json[^>]*>(.*?)</script>',t,re.S)][:3])
            print("TIME",re.findall(r'<time[^>]*>.*?</time>',t,re.S)[:5])
            c=re.sub(r'<(script|style|svg|head)\b.*?</\1>','',t,flags=re.S); c=re.sub(r'\s(class|style|srcset|sizes)="[^"]*"','',c); c=re.sub(r'\s+',' ',c)
            i=c.find('<main'); print("HTML",c[max(i,0):max(i,0)+5000])
            print("TERMOS",re.findall(r'href="([^"]*(?:termo|politica|privacidade|sobre)[^"]*)"',t)[:5])
        except Exception as e: print("erro",p,type(e).__name__,e)
P
python3 /tmp/sondar.py
