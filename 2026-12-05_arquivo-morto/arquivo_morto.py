"""Arquivo morto reversivel para uma fila de tarefas de agentes.

Move itens antigos da fila para um arquivo morto sem perder nada:
backup com hash antes, simulacao (seco), aplicacao, conferencia de soma
e desfazer a partir do manifesto.

Uso:
    python arquivo_morto.py seco     --fila fila.json --dias 7 [--hoje AAAA-MM-DD]
    python arquivo_morto.py aplicar  --fila fila.json --dias 7 [--hoje AAAA-MM-DD]
    python arquivo_morto.py conferir --manifesto fila.json.manifesto.json
    python arquivo_morto.py desfazer --manifesto fila.json.manifesto.json
    python arquivo_morto.py fechar   --manifesto fila.json.manifesto.json

Formato da fila: {"itens": [{"id": "...", "criado": "AAAA-MM-DD", ...}, ...]}
So usa a biblioteca padrao.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import sys
from pathlib import Path


def sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def ler(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    return json.loads(caminho.read_text(encoding="utf-8"))["itens"]


def gravar(caminho: Path, itens: list[dict]) -> None:
    caminho.write_text(json.dumps({"itens": itens}, ensure_ascii=False, indent=2), encoding="utf-8")


def separar(itens: list[dict], dias: int, hoje: dt.date) -> tuple[list[dict], list[dict]]:
    """Devolve (ficam, vao_ao_arquivo). Item sem data valida fica: na duvida, nao mexe."""
    limite = hoje - dt.timedelta(days=dias)
    ficam, vao = [], []
    for item in itens:
        try:
            criado = dt.date.fromisoformat(item["criado"])
        except (KeyError, ValueError):
            ficam.append(item)
            continue
        (vao if criado < limite else ficam).append(item)
    return ficam, vao


def chave(item: dict) -> str:
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def caminhos(fila: Path) -> tuple[Path, Path]:
    return fila.with_name(fila.name + ".arquivo.json"), fila.with_name(fila.name + ".manifesto.json")


def cmd_seco(fila: Path, dias: int, hoje: dt.date) -> int:
    ficam, vao = separar(ler(fila), dias, hoje)
    print(f"seco: {len(vao)} iriam ao arquivo, {len(ficam)} ficam (nada gravado)")
    for item in vao:
        print(f"  -> {item['id']} ({item['criado']})")
    return 0


def cmd_aplicar(fila: Path, dias: int, hoje: dt.date) -> int:
    arquivo, manifesto = caminhos(fila)
    if manifesto.exists():
        print("ja existe um manifesto: feche ou desfaca antes de aplicar de novo", file=sys.stderr)
        return 2
    itens = ler(fila)
    ficam, vao = separar(itens, dias, hoje)
    if not vao:
        print("nada a arquivar")
        return 0
    backup_fila = fila.with_name(fila.name + ".bak")
    shutil.copy2(fila, backup_fila)
    antes_arquivo = ler(arquivo)
    manifesto.write_text(json.dumps({
        "fila": fila.name,
        "backup": backup_fila.name,
        "sha256_backup": sha256(backup_fila),
        "n_original": len(itens),
        "n_arquivo_antes": len(antes_arquivo),
        "movidos": [chave(i) for i in vao],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    gravar(arquivo, antes_arquivo + vao)
    gravar(fila, ficam)
    rc = cmd_conferir(manifesto)
    if rc != 0:
        print("conferencia falhou: desfazendo", file=sys.stderr)
        cmd_desfazer(manifesto)
        return 1
    print(f"aplicado: {len(vao)} ao arquivo, {len(ficam)} ficam")
    return 0


def cmd_conferir(manifesto: Path) -> int:
    m = json.loads(manifesto.read_text(encoding="utf-8"))
    fila = manifesto.with_name(m["fila"])
    arquivo, _ = caminhos(fila)
    original = ler(manifesto.with_name(m["backup"]))
    agora = ler(fila) + ler(arquivo)[m["n_arquivo_antes"]:]
    soma_ok = len(agora) == m["n_original"]
    conteudo_ok = sorted(map(chave, agora)) == sorted(map(chave, original))
    print(f"conferir: soma {len(agora)}/{m['n_original']} {'ok' if soma_ok else 'FALHOU'}, "
          f"conteudo {'ok' if conteudo_ok else 'FALHOU'}")
    return 0 if soma_ok and conteudo_ok else 1


def cmd_desfazer(manifesto: Path) -> int:
    m = json.loads(manifesto.read_text(encoding="utf-8"))
    fila = manifesto.with_name(m["fila"])
    backup = manifesto.with_name(m["backup"])
    if sha256(backup) != m["sha256_backup"]:
        print("backup alterado desde o aplicar: nao restauro", file=sys.stderr)
        return 1
    arquivo, _ = caminhos(fila)
    shutil.copy2(backup, fila)
    gravar(arquivo, ler(arquivo)[: m["n_arquivo_antes"]])
    backup.unlink()
    manifesto.unlink()
    print("desfeito: fila restaurada do backup")
    return 0


def cmd_fechar(manifesto: Path) -> int:
    """Aceita o resultado: so fecha se a conferencia passa; ai apaga backup e manifesto."""
    if cmd_conferir(manifesto) != 0:
        print("conferencia falhou: nao fecho (use desfazer)", file=sys.stderr)
        return 1
    m = json.loads(manifesto.read_text(encoding="utf-8"))
    manifesto.with_name(m["backup"]).unlink()
    manifesto.unlink()
    print("fechado: arquivo morto aceito")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("acao", choices=["seco", "aplicar", "conferir", "desfazer", "fechar"])
    p.add_argument("--fila", type=Path)
    p.add_argument("--manifesto", type=Path)
    p.add_argument("--dias", type=int, default=7)
    p.add_argument("--hoje", type=dt.date.fromisoformat, default=dt.date.today())
    a = p.parse_args(argv)
    if a.acao in ("seco", "aplicar"):
        if not a.fila:
            p.error("--fila e obrigatorio")
        return (cmd_seco if a.acao == "seco" else cmd_aplicar)(a.fila, a.dias, a.hoje)
    if not a.manifesto:
        p.error("--manifesto e obrigatorio")
    return {"conferir": cmd_conferir, "desfazer": cmd_desfazer, "fechar": cmd_fechar}[a.acao](a.manifesto)


if __name__ == "__main__":
    sys.exit(main())
