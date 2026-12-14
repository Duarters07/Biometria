# Biometria - Projeto 5

**Access Control System for Executive Management & High-Security Vault**

**Grupo:**

- Duarte Santos (113304);
- Tiago Garcia (114184);
- Miguel Reis (108545);
- Diogo Silva (108212);

---

## Objetivo

A FinCorp S.A., instituição financeira multinacional sediada em Lisboa, sofreu duas intrusões no espaço de um ano - a clonagem de um cartão RFID e um PIN obtido por engenharia social. O Conselho de Administração decidiu **eliminar por completo cartões e PINs** e migrar para biometria.

Temos de desenhar **um** sistema de controlo de acessos que cubra **duas zonas com perfis de risco opostos**:

| Zona | Piso | População | Utilização | Alvos rígidos |
|---|---|---|---|---|
| Executive Suite | 15 | 12 membros do conselho (C-level) | fluxo contínuo, picos às 08-10 h e 17-19 h | FAR <= 1e-4 / FRR <= 2 % / t < 2 s |
| High-Security Vault | −2 | 4 signatários | 1-2 acessos por semana, 50 lux | FAR <= 1e-9 / licença bancária em risco |

Ambas dentro de **20 000 €** no total e sob o **Art. 9.º do RGPD**.

O enquadramento da cadeira é determinante: **não** desenvolvemos algoritmos de comparação. Especificamos equipamento comercial (COTS) face a normas ISO/IEC e demonstramos que a *combinação* cumpre o requisito.

### As cinco perguntas do cliente

1. **Seleção de modalidades** - que traços para cada zona, justificados pelos 7 fatores biométricos.
2. **Arquitetura de fusão** - um desenho multimodal com as contas que provam que atinge 1e-9.
3. **Análise de ameaças (PAD)** - deteção de vivacidade por sensor.
4. **Custo vs. segurança** - uma lista de materiais (BOM) com custos estimados a partir de folhas de especificações reais.
5. **Privacidade e RGPD** - o esquema de proteção de templates.

### A ideia de que depende todo o projeto

Retirar a credencial retira a *identidade declarada*, pelo que o sistema passa a opera em **modo de identificação (1:N)**:

```
FAR_system = 1 − (1 − FAR_comparison)^N  ≈  N × FAR_comparison

D-EXE-01   N = 12  →  FAR_comparison ≤ 8.3e-6
D-VLT-01   N = 4   →  FAR_comparison ≤ 2.5e-10
```

Nenhuma modalidade isolada atinge 2,5e-10 com um FNMR utilizável, o que torna a fusão obrigatória e não uma preferência de desenho.

---

## Organização das pastas

```
.
├── statements/                                 O enunciado
│   ├── Projetos_Biometria.pdf                  enunciado oficial: os 5 temas + as 3 etapas
│   └── Mail_ Projeto_Biometria.pdf             email do docente (instruções da A3)
│
├── work/                                       Notas de trabalho
│   ├── Markdowns/
│   │   ├── 01_Requirements_Specification.md    requisitos F-* / P-* / C-* / D-*
│   │   ├── 02_Modality_Matrix_and_Fusion.md    matriz dos 7 fatores, contas de fusão, sensibilidade
│   │   └── 03_Architecture_Diagram.md          arquitetura em Mermaid e ASCII
│   ├── Templates/                              modelo da folha A3 do docente (.drawio / .docx / .pdf)
│   ├── datasets/                               bases de dados públicas para o Relatório
│   ├── Acquisition/                            captura RD920 (Linux) e log do IriShield
│   ├── Algorithms/Iris/, Algorithms/Palm_Vein/ ArcIris, CompCode, fusao do vault, template protection
│   ├── Measurements/                           resultados (md, json, npz, graficos; sem imagens de pessoas)
│   └── *.pdf                                   exportações dos markdowns
│
├── iris_acquisition/log.csv                    log da aquisicao IriShield (as imagens nunca vao para o git)
│
├── Reports/
│   ├── Report_01/                              Problem Definition - LaTeX, compila com `make`
│   │   ├── main.tex
│   │   ├── body.tex
│   │   ├── imgs/
│   │   └── build/
│   ├── Report_02/                              System Architecture (entregue, 17 páginas)
│   └── Report_03/                              Implementation (entrega a 2026-12-17)
│
└── Presentations/                              Apresentações
    └── Presentation_03/                        (por adicionar) deck HTML, scripts das figuras, GIFs e galeria
```

Nao versionado (`.gitignore`): imagens biometricas de pessoas, `Aulas/` (material das aulas), MP4 e software dos fabricantes.

---

## Apresentações

| Etapa                   | Slides                                     |
|-------------------------|--------------------------------------------|
| 1 - Problem Definition  | [Link](https://canva.link/84q6i5iosr3ehhv) |
| 2 - System Architecture | `Presentations/Presentation_02.pdf` |
| 3 - Implementation      | Canva `DAHckpAYf4I`; figuras em `work/Assets/` - apresentar a 2026-12-17 |

---

## O que falta fazer

### Etapa 1 - Problem Definition / Relatório 1 + apresentação oral

> **Entregável:** a **folha A3** (metodologia A3 - ele diz *não* o relatório em LaTeX mas é melhor fazer). É entregue uma cópia a **cada um dos restantes grupos** e ao docente. A nota está fixada em **100 %** e é atribuída conjuntamente pelos colegas e pelo docente - se o grupo não a atingir, tem de melhorar a A3 e voltar a apresentá-la na aula seguinte.

Feito:

- [x] Especificação de requisitos, com IDs rastreáveis
- [x] Matriz de modalidades, reponderada para este cenário, e a aritmética da fusão
- [x] Arquitetura (dois pontos de operação, dois sensores)

Em falta:

- [x] **Produzir a folha A3 propriamente dita** a partir de `work/Templates/A3-Template.drawio`
- [x] Finalizar a apresentação e colocar em `Presentations/`
- [x] **Sincronizar o `03_Architecture_Diagram.md`** - mantém o ponto de operação antigo (`FMR_comp 1e-14`, `FAR_sys 4e-14`, `FRR 4,43 %`) enquanto o `02` e o Relatório 1 já usam o atual (`9e-14`, `3.6e-13`, `3,02 %`);
- [x] Ver Datasets publicos e mencionar na apresentação/report;
- [x] Acabar Report;
- [x] Finalizar a arquitetura e confirmar se os fatores biometricos são os adequados.

### Etapa 2 - System Architecture / Relatório 2

> **Entregável:** descrição da arquitetura com as devidas justificações, suportada por ensaios em dispositivos físicos de aquisição e por dados de bases públicas. **Máximo de 20 páginas.** O grupo tem de contemplar todas as dimensões abrangidas pelos **9 módulos** da cadeira.

Feito: `Reports/Report_02` (17 páginas) e `Presentations/Presentation_02.pdf`. Suite com palm vein (CompCode), vault com íris L AND íris R AND palm vein (ArcIris + CompCode; no Relatório 3 passa a fusão por soma com pisos, ver `work/Measurements/fusion/fusion.md`), piloto do RD920 em `work/Measurements/`.

### Etapa 3 - Implementation / Relatório 3 + apresentação final

> **Entregável:** relatório final com o detalhe da implementação, mais o código desenvolvido. Apresentado na última aula. Avaliado em 50 % pelos colegas e 50 % pelo docente.

**Data: 2026-12-17** (apresentação e submissão do Relatório 3).

- [x] Etapa 0 - pendentes do Relatório 2 (contagem PolyU, FAR do vault coerente, docs atualizados)
- [ ] Etapa 1 - fusão do vault, compromissos do relatório do Module 7 (`Aulas/module7-report-1.pdf`), resultados em `work/Measurements/fusion/fusion.md`; vault com no máximo 2 repetições (FAR 4,8e-10, FRR 0,91 %):
  - [x] correlação L/R da íris (genuínos e impostores) no CASIA-Thousand
  - [x] utilizadores virtuais íris (CASIA) + palma (PolyU), cerca de 20 emparelhamentos aleatórios
  - [x] fusão por candidato (os 3 scores contra o mesmo signatário)
  - [x] normalização Median/MAD, soma ponderada com pisos por traço
  - [x] FAR por convolução das PDFs marginais dos impostores, FRR com as tentativas genuínas reais
  - [x] pisos, pesos e τ pela fronteira de Pareto no dev, DET do vault no test, AND como base
  - [x] linha "palma falsificada" (FMR_piso_L × FMR_piso_R)
  - [ ] suite: vários templates por palma no PolyU, tabela da margem da FAR (retries × templates × duas mãos)
  - [ ] secção no Relatório 3 e 3 slides na apresentação (ver `work/Measurements/fusion/fusion.md`)
- [x] Etapa 2 - ROI do RD920 pelos vales dos dedos (FNMR 42,9 % para 17,2 %), pesquisa de rotação recalibrada no PolyU (11,3 %), dicas de pose (`work/Measurements/palm_rd920/compcode_rd920.md`)
- [ ] Etapa 3 - protótipo integrado: enrolment, porta da suite (1:N ao vivo), porta do vault, base de templates, log, apagar utilizador
- [x] Etapa 4 - proteção de templates (permutação com chave no CompCode, rotação com chave no ArcIris), ISO/IEC 24745
- [ ] Etapa 5 - PAD: palma impressa e ecrã no RD920, íris impressa, APCER / BPCER (ISO/IEC 30107-3), no fim
- [ ] Etapa 6 - aquisição só para validar que funciona e mostrar limitações (estatística vem dos datasets):
  - [x] íris no IriShield, sessão 1, 4 membros (FNMR 2 % sem óculos, 44 % com óculos, 0 de 378 impostores)
  - [ ] palma no RD920 com os 4 membros (cerca de 5 imagens por mão, serve também o enrolment da demo)
  - [x] fairness no GMBAMU por sexo e idade (`work/Measurements/fairness/fairness_gmbamu.md`)
- [ ] Etapa 7 - BOM final e análise crítica dos datasheets
- [ ] Etapa 8 - Relatório 3, apresentação, demo e entrega do código
