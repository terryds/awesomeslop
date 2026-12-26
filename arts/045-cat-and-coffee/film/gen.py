# gen.py <out.png> <size> <promptfile> [ref.png]  - OpenAI direct, logs cost
import sys,json,os,base64,urllib.request,uuid
K=open(os.path.expanduser("~/.config/openai/key")).read().strip().split("=")[-1]
out,size,pf=sys.argv[1:4]; ref=sys.argv[4] if len(sys.argv)>4 else None
P={"model":"gpt-image-2.6-flare","prompt":open(pf).read(),"size":size,"quality":"high","n":"1"}
if ref:
    b=uuid.uuid4().hex; body=b""
    for k,v in P.items(): body+=f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    body+=f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="ref.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+open(ref,"rb").read()+f'\r\n--{b}--\r\n'.encode()
    url,ct="edits",f"multipart/form-data; boundary={b}"
else:
    P["n"]=1; body=json.dumps(P).encode(); url,ct="generations","application/json"
try: d=json.load(urllib.request.urlopen(urllib.request.Request("https://api.openai.com/v1/images/"+url,body,{"Authorization":"Bearer "+K,"Content-Type":ct}),timeout=280))
except urllib.error.HTTPError as e: sys.exit(out+" HTTP "+str(e.code)+" "+e.read().decode()[:600])
open(out,"wb").write(base64.b64decode(d["data"][0]["b64_json"]))
u=d.get("usage",{}); c=u.get("input_tokens",0)/1e6*8+u.get("output_tokens",0)/1e6*30
print(out,u.get("input_tokens"),u.get("output_tokens"),f"${c:.3f}"); open("cost.log","a").write(f"{out} {c:.4f}\n")
