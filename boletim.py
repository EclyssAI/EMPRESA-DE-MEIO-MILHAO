"""Publica uma edição local do boletim de versões a partir do índice PyPI."""

import argparse
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen


PACKAGES = {"fastapi": "FastAPI", "django": "Django", "pydantic": "Pydantic"}
WINDOW = timedelta(days=30)
PAYLOAD_LIMIT = 32 * 1024 * 1024
# PyPI fornece identificadores normalizados segundo a PEP 440.
STABLE = re.compile(r"(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*(?:\.post[0-9]+)?")


@dataclass(frozen=True)
class Release:
    version: str
    published: datetime


def source(package):
    return f"https://pypi.org/pypi/{package}/json"


def package_name(value):
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,198}[A-Za-z0-9])?", value):
        raise argparse.ArgumentTypeError("informe um nome de projeto válido no PyPI")
    return re.sub(r"[-_.]+", "-", value).lower()


def read_releases(package):
    request = Request(source(package), headers={"Accept": "application/json"})
    with urlopen(request, timeout=20) as response:
        payload = response.read(PAYLOAD_LIMIT + 1)
    if len(payload) > PAYLOAD_LIMIT:
        raise ValueError(f"{package} ultrapassou o limite de leitura")
    document = json.loads(payload)
    if package_name(document["info"]["name"]) != package:
        raise ValueError(f"Resposta inesperada para {package}")
    releases = []
    for version, files in document["releases"].items():
        if STABLE.fullmatch(version):
            uploads = [
                datetime.fromisoformat(file["upload_time_iso_8601"]).astimezone(UTC)
                for file in files if file["yanked"] is False
            ]
            if uploads:
                releases.append(Release(version, min(uploads)))
    if not releases:
        raise ValueError(f"Nenhuma versão estável disponível para {package}")
    return releases


def utc_text(instant):
    return instant.strftime("%d/%m/%Y às %H:%M:%S UTC")


def render(observed, cutoff):
    boundary, start = cutoff - WINDOW, cutoff - WINDOW * 2
    rows = []
    recent = []
    for package, releases in observed.items():
        current = [item for item in releases if boundary <= item.published < cutoff]
        previous = sum(start <= item.published < boundary for item in releases)
        recent.extend((item.published, package, item.version) for item in current)
        delta = len(current) - previous
        rows.append(f'<tr><th scope="row"><a href="{source(package)}">{PACKAGES.get(package, package)}</a></th>'
                    f'<td>{previous}</td><td>{len(current)}</td><td>{delta:+d}</td></tr>')

    entries = []
    for date, package, version in sorted(recent, reverse=True)[:12]:
        link = f"https://pypi.org/project/{package}/{version}/"
        entries.append(f'<li><a href="{escape(link)}">{PACKAGES.get(package, package)} {escape(version)}</a>'
                       f' <small>{utc_text(date)}</small></li>')
    return f"""<!doctype html>
<html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Boletim de versões Python</title>
<style>
:root{{color-scheme:light;font:17px/1.55 system-ui,sans-serif;color:#152922;background:#f4f7f5}}
body{{max-width:50rem;margin:auto;padding:clamp(1rem,5vw,4rem)}}
h1{{line-height:1.08;font-size:clamp(2rem,6vw,3.4rem);letter-spacing:-.04em}}
h2{{font-size:1.35rem;margin-top:2rem}} a{{color:#00564d}}
table{{width:100%;border-collapse:collapse;background:white}} th,td{{padding:.65em .4em;border-bottom:1px solid #ccd9d3}}
td,th{{text-align:right}}th:first-child{{text-align:left}}small{{color:#42554d}}li{{margin-bottom:.35rem}}
</style><main><h1>Boletim de versões Python</h1><p>Edição de {utc_text(cutoff)}.</p>
<h2>Ritmo de publicação</h2>
<p>Versões estáveis publicadas nos últimos 30 dias pelos projetos acompanhados: <strong>{len(recent)}</strong>.</p>
<table><thead><tr><th scope="col">Projeto</th><th scope="col">30 dias anteriores</th>
<th scope="col">Últimos 30 dias</th><th scope="col">Diferença</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>Publicações recentes</h2><p>Até 12 versões da janela atual, da mais recente para a mais antiga.</p>
{('<ol>' + ''.join(entries) + '</ol>') if entries else '<p>Nenhuma publicação no período.</p>'}
<h2>Períodos e fonte</h2><p>Janela anterior de {utc_text(start)} até {utc_text(boundary)}.
Janela atual de {utc_text(boundary)} até {utc_text(cutoff)}. Cada período inclui o início e exclui o fim.</p>
<p>Fonte primária nas ligações da tabela. Cada versão estável de qualquer série conta uma vez,
na data do primeiro arquivo disponível que o mantenedor não retirou de circulação no PyPI.</p></main></html>
"""


def publish(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".boletim-", delete=False) as output:
            temporary = Path(output.name)
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="arquivo HTML de destino")
    parser.add_argument("--package", action="append", type=package_name,
                        help="projeto PyPI a acompanhar (repetível, até 20 projetos). "
                             "Padrão: FastAPI, Django e Pydantic.")
    args = parser.parse_args()
    packages = list(dict.fromkeys(args.package or PACKAGES))
    if len(packages) > 20:
        parser.error("selecione no máximo 20 projetos")
    cutoff = datetime.now(UTC).replace(microsecond=0)
    try:
        observed = {package: read_releases(package) for package in packages}
        publish(args.output, render(observed, cutoff))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Falha ao produzir o boletim: {error}", file=sys.stderr)
        return 1
    print(f"Edição de {utc_text(cutoff)} disponível em {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
