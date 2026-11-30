# Checklist de submissão

Marcado só o que foi verificado em 2026-11-29. `[x]` verificado · `[ ]` pendente · **(externo)** depende de decisão ou ação fora desta revisão.

## Código e testes
- [x] Suíte completa executada: 942 passam, 22 ignorados, 5 falham ([`estado_final_projeto.md`](estado_final_projeto.md)).
- [x] As 5 falhas são as mesmas de antes das alterações, com causa e comando documentados.
- [ ] Testes de navegador (`tests/e2e`) executados: não rodaram (variáveis `PLAYWRIGHT_CORE` e `CHROME_PATH` ausentes). **(externo)**
- [ ] Regenerar `data/processed/fase3_web/` para zerar as 5 falhas: não feito; altera dado distribuído e exige autorização. **(externo)**
- [x] Testes novos para classes, coletivo, pedestres, carros, camada e build opt-in.

## Produto
- [x] Quatro abas preservadas; build padrão idêntico ao anterior (testado).
- [x] Filtros de mobilidade opcionais, desligados por padrão, com consulta ao clicar (capturas reais).
- [ ] Verificação em celular e com `--fase3` e `--drenagem` ligadas: não feita.
- [x] Camada enviada ao R2 e verificada pela URL pública: 3.538 de 3.538 objetos conferem (tamanho, SHA-256 do original, encoding, cache-control e content-type) e o `meta.json` bate com o manifesto (`mobilidade-9219c7c26844`).
- [x] `mobilidade_publicada` ligada em `config/publicacao.json`; o build de produção declara a camada com o hash esperado do `meta.json`.
- [ ] Mobilidade visível no site público: falta o deploy do Pages (`publicar-site.yml`, manual). **(externo)**

## Dados e fontes
- [x] Manifesto: 9 SHA-256 conferidos; contagens conferidas.
- [x] Nada de m² de A e B, texto de notícias ou caminho de máquina na camada distribuível (testado).
- [ ] Licença do GTFS da EPTC relida no portal. **Decisão da autora nesta revisão: publicar linhas e paradas antes de relê-la**; a camada leva a atribuição à EPTC e o risco fica registrado. **(externo)**
- [ ] Regularização documental de Profill e drenagem (`base_legal_dados.md`). **(externo)**
- [x] Feed GTFS declarado vencido em todas as saídas.

## Documentação
- [x] README só com o vigente; conteúdo antigo preservado em [`historico_frentes_arquivadas.md`](historico_frentes_arquivadas.md).
- [x] Arquitetura, regras, decisões e mudanças em [`documentacao_tecnica_final.md`](documentacao_tecnica_final.md) (seção 12).
- [x] Catálogo e índice atualizados; `test_documentacao` passa.
- [x] Links relativos conferidos; sem termos proibidos (varredura).
- [x] Storytelling com afirmações marcadas ([`storytelling_entrega.md`](storytelling_entrega.md)).
- [ ] Resumo executivo e material de apresentação novos: não criados; reaproveitar `roteiro_apresentacao*.md` e o storytelling.

## Evidências
- [x] Capturas reais: [`01`](figuras/mobilidade_01_filtros_desligados.png), [`02`](figuras/mobilidade_02_filtros_ligados.png), [`03`](figuras/mobilidade_03_consulta_do_trecho.png).
- [ ] Evidência de campo: **não existe** no repositório nem no backup do Drive.
- [ ] Mapa de áreas atingidas de 2024: não existe nos dados.

## Git
- [x] Alterações em um commit em `develop`, em nome da autora; nenhum deploy executado (os fluxos de publicação são manuais).
- [ ] Deploy do Pages com a mobilidade: não feito (o push não dispara publicação). **(externo)**
