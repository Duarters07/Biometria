# Biometria - Projeto 5

**Access Control System for Executive Management & High-Security Vault**

**Grupo:** 

- Duarte Santos (113304);
- Tiago Garcia (xxxxxx);
- Miguel Reis (xxxxxx);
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
│   └── *.pdf                                   exportações dos markdowns
│
├── Reports/
│   ├── Report_01/                              Problem Definition - LaTeX, compila com `make`
│   │   ├── main.tex
│   │   ├── body.tex 
│   │   ├── imgs/
│   │   └── build/ 
│   ├── Report_02/                              System Architecture (por começar)
│   └── Report_03/                              Implementation (por começar)
│
└── Presentations/                              Apresentações
```

---

## Apresentações

| Etapa                   | Slides                                     |
|-------------------------|--------------------------------------------|
| 1 - Problem Definition  | [Link](https://canva.link/84q6i5iosr3ehhv) |
| 2 - System Architecture | - |
| 3 - Implementation      | - |

---

## O que falta fazer

### Etapa 1 - Problem Definition / Relatório 1 + apresentação oral

> **Entregável:** a **folha A3** (metodologia A3 - ele diz *não* o relatório em LaTeX mas é melhor fazer). É entregue uma cópia a **cada um dos restantes grupos** e ao docente. A nota está fixada em **100 %** e é atribuída conjuntamente pelos colegas e pelo docente - se o grupo não a atingir, tem de melhorar a A3 e voltar a apresentá-la na aula seguinte.

Feito:

- [x] Especificação de requisitos, com IDs rastreáveis
- [x] Matriz de modalidades, reponderada para este cenário, e a aritmética da fusão
- [x] Arquitetura (dois pontos de operação, dois sensores)

Em falta:

- [ ] **Produzir a folha A3 propriamente dita** a partir de `work/Templates/A3-Template.drawio`
- [ ] Finalizar a apresentação e colocar em `Presentations/`
- [ ] **Sincronizar o `03_Architecture_Diagram.md`** - mantém o ponto de operação antigo (`FMR_comp 1e-14`, `FAR_sys 4e-14`, `FRR 4,43 %`) enquanto o `02` e o Relatório 1 já usam o atual (`9e-14`, `3.6e-13`, `3,02 %`);
- [ ] Ver Datasets publicos e mencionar na apresentação/report;
- [ ] Acabar Report;
- [ ] Finalizar a arquitetura e confirmar se os fatores biometricos são os adequados.

### Etapa 2 - System Architecture / Relatório 2

> **Entregável:** descrição da arquitetura com as devidas justificações, suportada por ensaios em dispositivos físicos de aquisição e por dados de bases públicas. **Máximo de 20 páginas.** O grupo tem de contemplar todas as dimensões abrangidas pelos **9 módulos** da cadeira.

TBD

### Etapa 3 - Implementation / Relatório 3 + apresentação final

> **Entregável:** relatório final com o detalhe da implementação, mais o código desenvolvido. Apresentado na última aula. Avaliado em 50 % pelos colegas e 50 % pelo docente.

TBD
