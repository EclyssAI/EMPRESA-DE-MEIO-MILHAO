"""Apura o faturamento acumulado em USD a partir de um extrato local.

O CSV em UTF-8 deve conter, nesta ordem, event_id,type,amount_cents,currency.
Use um identificador estável e único da transação, type igual a sale ou refund,
amount_cents como inteiro positivo em centavos e currency igual a USD.
Inclua vendas efetivamente pagas e reembolsos efetivados desde o início.
Cada reembolso tem seu próprio identificador. Ao combinar provedores,
prefixe os identificadores com o nome da origem para evitar colisões.
Repetições idênticas do mesmo evento contam uma única vez.

Um extrato apenas com cabeçalho exige --confirmar-sem-movimento para apurar
zero. Use essa opção somente se a fonte confirmou a ausência de transações.
A apuração usa os valores informados, sem descontar tarifas ou impostos.
"""

import argparse
import csv
import re
from pathlib import Path


CABECALHO = ["event_id", "type", "amount_cents", "currency"]
META_CENTAVOS = 50_000_000


def apurar(caminho: Path, confirmar_vazio: bool) -> tuple[int, int, int]:
    eventos = {}
    totais = {"sale": 0, "refund": 0}
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        linhas = csv.reader(arquivo, strict=True)
        if next(linhas, None) != CABECALHO:
            raise ValueError("Cabeçalho esperado: " + ",".join(CABECALHO))
        for linha in linhas:
            if len(linha) != len(CABECALHO):
                raise ValueError(f"Linha {linhas.line_num} com número incorreto de campos.")
            evento, tipo, valor, moeda = linha
            if not evento.strip() or evento.strip() != evento:
                raise ValueError(f"Linha {linhas.line_num} com event_id vazio ou com espaços nas bordas.")
            if tipo not in totais or moeda != "USD":
                raise ValueError(f"Linha {linhas.line_num} exige sale ou refund e moeda USD.")
            if not re.fullmatch(r"[0-9]+", valor) or int(valor) <= 0:
                raise ValueError(f"Linha {linhas.line_num} exige valor inteiro positivo em centavos.")
            registro = (tipo, int(valor))
            if evento in eventos:
                if eventos[evento] != registro:
                    raise ValueError(f"Linha {linhas.line_num} reutiliza event_id com dados conflitantes.")
                continue
            eventos[evento] = registro
            totais[tipo] += registro[1]
    if not eventos and not confirmar_vazio:
        raise ValueError("Extrato sem eventos. Confira a fonte antes de usar --confirmar-sem-movimento.")
    return len(eventos), totais["sale"], totais["refund"]


def usd(centavos: int) -> str:
    dolares, resto = divmod(abs(centavos), 100)
    inteiro = f"{dolares:,}".replace(",", ".")
    sinal = "-" if centavos < 0 else ""
    return f"{sinal}US$ {inteiro},{resto:02d}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("extrato", type=Path, help="caminho do CSV com o histórico completo em USD")
    parser.add_argument("--confirmar-sem-movimento", action="store_true",
                        help="aceita cabeçalho sem eventos após conferência da fonte")
    args = parser.parse_args()
    try:
        quantidade, vendas, reembolsos = apurar(args.extrato, args.confirmar_sem_movimento)
    except (ValueError, OSError, csv.Error) as erro:
        parser.exit(2, f"Apuração indisponível. {erro}\n")
    liquido = vendas - reembolsos
    print(f"Eventos distintos no extrato: {quantidade}")
    print(f"Vendas brutas: {usd(vendas)}")
    print(f"Reembolsos: {usd(reembolsos)}")
    print(f"Faturamento acumulado após reembolsos: {usd(liquido)}")
    print(f"Restante para a meta de {usd(META_CENTAVOS)}: {usd(max(0, META_CENTAVOS - liquido))}")


if __name__ == "__main__":
    main()
