"""Atualiza as galerias (um vetor por carta e idioma) com o que apareceu de novo nas fontes e monta os arquivos da próxima release.
uso: gerar.py PASTA   (PASTA com os arquivos da release atual; ela é atualizada no lugar). Variáveis: LIMITE (máximo de imagens novas por jogo, p/ teste), HORAS.
Só acrescenta: carta que sumir de uma fonte continua na galeria; imagem que falhar é tentada de novo na próxima vez."""
import gzip, hashlib, io, json, os, sys, threading, time, datetime, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor, FIRST_COMPLETED, wait
from pathlib import Path
import numpy as np, onnxruntime as ort
from PIL import Image

W, H, DIM, ESCALA = 200, 280, 256, 400.0  # int8 = valor x ESCALA; nenhum valor do modelo passa de 0,31
MODELO = "modelo-2"  # um modelo para os três jogos (train3.py); outro modelo pede galerias novas do zero, em outra release
BUSCA = 196608  # vetores que cabem na busca rápida do app (CAPACITY em searchModel.ts)
CHEIAS = []  # jogos perto do limite: o gerador publica e falha, para alguém ver
AGENT = "magic-scanner-reconhecimento/1.0"
LIMITE = int(os.environ.get("LIMITE") or 0)
FIM = time.time() + float(os.environ.get("HORAS") or 5) * 3600
TCGDEX = "https://api.tcgdex.net/v2"


def baixar(url, tentativas=3):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"}), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == tentativas - 1:
                raise
        except Exception:
            if i == tentativas - 1:
                raise
        time.sleep(2 + 3 * i)


ler = lambda url: json.loads(baixar(url, 6))


# Cada fonte devolve [(id, número, total ou coleção, idioma, [urls da imagem])].
def pokemon():
    pocket = {s["id"] for s in ler(f"{TCGDEX}/en/series/tcgp")["sets"]}
    achadas = []
    for lang in ("en", "pt", "fr", "ja"):
        sets = [s for s in ler(f"{TCGDEX}/{lang}/sets") if s["id"] not in pocket]
        with ThreadPoolExecutor(8) as ex:
            for s in ex.map(lambda s: ler(f"{TCGDEX}/{lang}/sets/{urllib.request.quote(s['id'])}"), sets):
                serie = "swsh" if s["id"].startswith("swsh") else "sv" if s["id"].startswith("sv") else None
                for c in s["cards"]:
                    urls = [c["image"] + "/high.webp"] if c.get("image") else []
                    if not urls and serie and lang != "ja":  # a API nem sempre informa a imagem das coleções novas
                        urls = [f"https://assets.tcgdex.net/{lang}/{serie}/{s['id'].removesuffix('gg')}/{c['localId']}/high.webp"]
                    if urls:
                        cid = ("ja:" if lang == "ja" else "") + c["id"]
                        achadas.append((cid, c["localId"], s["cardCount"]["official"], lang, [urllib.request.quote(u, safe=":/%") for u in urls]))
    return achadas


def magic():
    uri = ler("https://api.scryfall.com/bulk-data/default_cards")["jsonl_download_uri"]
    achadas = []
    for linha in gzip.GzipFile(fileobj=io.BytesIO(baixar(uri))):  # uma carta por linha
        c = json.loads(linha)
        if c.get("digital") or c.get("image_status") in ("missing", "placeholder"):
            continue
        img = c.get("image_uris") or (c.get("card_faces") or [{}])[0].get("image_uris")
        if img:
            achadas.append((c["id"], c["collector_number"], c["set"], c["lang"], [img["normal"]]))
    assert achadas, "arquivo do Scryfall sem cartas"
    return achadas


def yugioh():
    # Uma entrada por arte (o id da imagem é o código impresso na carta). O YGOPRODeck pede para baixar e guardar, sem passar de 20 pedidos por segundo.
    return [(str(i["id"]), "", "", "en", [i["image_url_small"]]) for c in ler("https://db.ygoprodeck.com/api/v7/cardinfo.php")["data"] for i in c["card_images"]]


JOGOS = {"pokemon": (pokemon, 24), "magic": (magic, 16), "yugioh": (yugioh, 6)}
vez, trava = [0.0], threading.Lock()


def imagem(jogo, urls):
    if jogo == "yugioh":  # no máximo ~12 pedidos por segundo
        with trava:
            vez[0] = max(vez[0] + 0.08, time.time())
            quando = vez[0]
        time.sleep(max(0, quando - time.time()))
    for u in urls:
        try:
            im = Image.open(io.BytesIO(baixar(u))).convert("RGB").resize((W, H), Image.LANCZOS)
            return np.asarray(im, np.float32)[None] / 255
        except Exception:
            pass
    return None


def carregar(pasta, jogo):
    """-> manifest ou None, {(id, idioma): (número, total, vetor int8)}"""
    m = pasta / f"{jogo}.json"
    if not m.exists():
        return None, {}
    m = json.loads(m.read_text(encoding="utf-8"))
    cartas = json.loads((pasta / m["arquivos"]["cartas"]).read_text(encoding="utf-8"))
    v = np.fromfile(pasta / m["arquivos"]["vetores"], np.int8).reshape(-1, m["dim"])
    chaves = [(c[0], l, c[1], c[2]) for c in cartas for l in c[3].split(",")]
    assert len(chaves) == len(v), f"{jogo}: galeria da release inconsistente"
    return m, {(i, l): (n, t, v[k]) for k, (i, l, n, t) in enumerate(chaves)}


def salvar(pasta, jogo, antigo, tudo, versao):
    cartas = {}
    for (cid, lang), (n, t, _) in tudo.items():
        cartas.setdefault(cid, [cid, n, t, []])[3].append(lang)
    cartas = [cartas[i] for i in sorted(cartas)]
    vetores = np.stack([tudo[(c[0], l)][2] for c in cartas for l in sorted(c[3])])
    for c in cartas:
        c[3] = ",".join(sorted(c[3]))
    arquivos = dict(modelo=f"{MODELO}.tflite", cartas=f"{jogo}-cartas-{versao}.json", vetores=f"{jogo}-vetores-{versao}.bin")
    (pasta / arquivos["cartas"]).write_text(json.dumps(cartas, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    vetores.tofile(pasta / arquivos["vetores"])
    if antigo:
        for k in ("cartas", "vetores"):
            if antigo["arquivos"][k] != arquivos[k]:
                (pasta / antigo["arquivos"][k]).unlink()
    dados = {k: (pasta / v).read_bytes() for k, v in arquivos.items()}
    (pasta / f"{jogo}.json").write_text(json.dumps(dict(versao=versao, dim=DIM, escala=ESCALA, arquivos=arquivos, bytes={k: len(d) for k, d in dados.items()}, md5={k: hashlib.md5(d).hexdigest() for k, d in dados.items()})), encoding="utf-8")
    return len(cartas), len(vetores)


def atualizar(pasta, jogo, rede, versao):
    fonte, ligacoes = JOGOS[jogo]
    antigo, tudo = carregar(pasta, jogo)
    assert not antigo or abs(antigo["escala"] - ESCALA) < 1e-6, "escala diferente da galeria publicada"
    novas = list({(c[0], c[3]): c for c in fonte() if (c[0], c[3]) not in tudo}.values())
    if LIMITE:
        novas = novas[:LIMITE]
    print(f"{jogo}: {len(tudo)} vetores na release, {len(novas)} imagens para tentar", flush=True)
    feitas = falhas = cortes = 0
    fila = iter(novas)
    with ThreadPoolExecutor(ligacoes) as ex:
        andando = {}
        while True:
            while len(andando) < ligacoes * 3 and time.time() < FIM:
                c = next(fila, None)
                if c is None:
                    break
                andando[ex.submit(imagem, jogo, c[4])] = c
            if not andando:
                break
            prontos, _ = wait(andando, return_when=FIRST_COMPLETED)
            for p in prontos:
                c, x = andando.pop(p), p.result()
                if x is None:
                    falhas += 1
                    continue
                v = rede.run(None, {"image": x.transpose(0, 3, 1, 2)})[0][0] * ESCALA
                cortes += int((np.abs(v) > 127).any())
                tudo[(c[0], c[3])] = (c[1], c[2], np.clip(np.round(v), -127, 127).astype(np.int8))
                feitas += 1
                if feitas % 2000 == 0:
                    print(f"{jogo}: {feitas}/{len(novas)} (falhas {falhas})", flush=True)
    print(f"{jogo}: +{feitas} vetores, {falhas} sem imagem, {cortes} com algum valor cortado", flush=True)
    if len(tudo) > BUSCA * 9 // 10:
        CHEIAS.append(f"{jogo}: {len(tudo)} de {BUSCA} vetores da busca rápida")
    if feitas:
        print(jogo, "agora: %d cartas, %d vetores" % salvar(pasta, jogo, antigo, tudo, versao), flush=True)
    return feitas


def main(pasta):
    rede = ort.InferenceSession(str(pasta / f"{MODELO}.onnx"), providers=["CPUExecutionProvider"])
    versao = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d-%H%M")
    total, erros = 0, []
    for jogo in (os.environ.get("JOGOS") or "pokemon,magic,yugioh").split(","):
        try:  # uma fonte fora do ar não segura as outras
            total += atualizar(pasta, jogo, rede, versao)
        except Exception as e:
            erros.append(f"{jogo}: {e!r}")
            print("ERRO", erros[-1], flush=True)
    for aviso in CHEIAS:
        erros.append(aviso)
        print("ERRO", aviso, flush=True)
    with open(os.environ.get("GITHUB_OUTPUT") or os.devnull, "a") as f:
        f.write(f"novas={total}\nversao={versao}\nerros={len(erros)}\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
