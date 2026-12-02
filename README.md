# Boletim de versões Python

Gere um relatório HTML em português para a reunião de manutenção da sua equipe. Ele compara dois períodos consecutivos de 30 dias e traz links diretos para as versões recentes dos pacotes que você acompanha. O relatório pode ser aberto offline. A geração consulta o PyPI pela internet.

## Primeira edição

Requer Python 3.11 ou posterior com a biblioteca padrão. Extraia o kit e, no diretório que contém boletim.py, execute:

```sh
python3 boletim.py --output boletim.html
```

Abra boletim.html no navegador. Para escolher sua lista, repita a opção de pacote:

```sh
python3 boletim.py --package requests --package django --output minha-equipe.html
```

O relatório considera lançamentos estáveis das séries mantidas. Confira a série compatível com o seu projeto antes de planejar uma atualização. As datas e as fronteiras de cada janela aparecem na edição.

## Geração diária

O kit inclui .github/workflows/boletim.yml. Em um repositório seu com GitHub Actions habilitado, adicione esse arquivo e boletim.py à branch padrão. Personalize os argumentos do comando no workflow para acompanhar seus pacotes. Em *Actions → Gerar boletim*, use *Run workflow* para conferir a primeira edição. Baixe o artefato boletim da execução concluída. O agendamento solicita uma nova edição às 07h17 de São Paulo e a execução depende da disponibilidade do GitHub e do PyPI. A visibilidade do artefato segue as permissões do repositório.

A atualização do arquivo local só ocorre depois de uma coleta completa. Se a coleta falhar, consulte a mensagem do comando e mantenha a última edição até a próxima tentativa.
