# 🛠️ IT Service Desk Analytics

**Português** · [English](README.en.md) · [日本語](README.ja.md)

Dashboard interativo e análise de desempenho de um service desk de TI: SLA, backlog, demanda, carga da equipe e satisfação dos usuários. Tudo isso em um app Streamlit em **três idiomas (PT / EN / JA)**.

> Projeto de portfólio desenvolvido ao concluir a trilha **Análise de Dados com IA** da [Asimov Academy](https://asimov.academy) (dez/2026). Toda a análise foi construída com apoio de IA generativa (Claude Code), da geração dos dados à redação dos insights.

<!-- Depois de rodar o app, salve um print em docs/dashboard.png e descomente a linha abaixo -->
<!-- ![Dashboard](docs/dashboard.png) -->

---

## 🎯 O problema

A **Nimbus Logística S.A.** (empresa fictícia, ~1.800 funcionários, 5 unidades) recebe cerca de **480 chamados de TI por mês**. A gerência quer responder:

1. Estamos cumprindo o SLA? Onde e quando não?
2. Quais categorias e equipes são gargalos?
3. Quando a demanda chega, e a escala acompanha?
4. A carga está bem distribuída entre os analistas?
5. O que mais afeta a satisfação do usuário?

## 📊 Principais resultados (base completa, jan/2025 – nov/2026)

| Indicador | Valor |
|---|---|
| Chamados analisados | **11.149** |
| SLA de resolução | **79,2%** (meta interna: 85%) |
| SLA de 1ª resposta | **91,2%** |
| Tempo mediano de resolução | **9,8 h** |
| Resolução no 1º nível (FCR) | **74,9%** |
| CSAT médio | **4,05 / 5** |

**Achados:**

1. **ERP é o maior gargalo.** Só 35% dos chamados de ERP cumprem o SLA, contra 79% no geral. 56% são escalonados e cada um troca de mãos ~1,9 vez.
2. **Incidente de rede em março/2026.** A semana de 09/03/2026 teve 60% mais chamados que uma semana típica, 46% deles de Rede (queda de VPN).
3. **Crise de capacidade no 3º trimestre de 2026.** Após a saída de dois analistas em junho, o SLA caiu para 67% em agosto e o backlog médio quase dobrou. Com duas contratações em outubro, voltou a 85% em novembro.
4. **Um analista sobrecarregado.** Um analista de Aplicações N2 recebe 1,5× a carga média da equipe e resolve mais devagar (mediana de 31 h contra 23 h da equipe).
5. **SLA violado derruba a satisfação.** CSAT de 2,8 quando o SLA é violado contra 4,4 quando é cumprido. Reabertura tem impacto parecido (2,6 contra 4,1).
6. **Segunda-feira concentra a demanda**, 24% acima dos outros dias úteis, com picos às 9h–11h e 14h–16h.
7. **Chat é o canal mais rápido** no 1º nível (mediana de 5,5 h contra 8,5 h no portal).

**Recomendações:** base de conhecimento de ERP para o N1 e dono único por chamado, reforço de escala às segundas, monitoramento do índice de carga por analista, planejamento de capacidade antecipado e incentivo ao chat para demandas simples.

> Os insights da aba **💡 Insights** são **calculados automaticamente** a partir dos filtros. Mude o período ou a categoria e o texto se atualiza.

## 🖥️ O dashboard

| Aba | O que mostra |
|---|---|
| 📊 Visão geral | 10 KPIs com variação vs. período anterior, volume mensal × SLA, backlog diário |
| ⏱️ SLA | Cumprimento por prioridade e categoria, distribuição dos tempos de resolução |
| 📥 Demanda | Mapa de calor dia × hora, volume por categoria, canal, departamento e unidade |
| 👥 Equipe | Carga por analista, índice de carga, SLA e CSAT individuais |
| ⭐ Satisfação | Distribuição de notas, fatores que derrubam o CSAT, tendência mensal |
| 💡 Insights | Achados automáticos, recomendações e metodologia |
| 🗂️ Dados | Amostra dos dados filtrados e download em CSV |

Filtros: período, categoria, prioridade, equipe e canal. Idioma: seletor no topo da barra lateral.

## 🧰 Stack

- **Python** · **pandas** · **NumPy**: geração de dados e métricas
- **Streamlit**: aplicação web
- **Plotly**: gráficos interativos
- **pytest**: testes da camada de métricas
- **Claude Code**: desenvolvimento assistido por IA

## 🤖 Como a IA foi usada

Seguindo o fluxo ensinado na trilha (*Análise de dados em 10 minutos com Claude Code*, *Seu Primeiro Dashboard com IA*):

1. **Desenho do cenário:** definição da empresa fictícia, das métricas de service desk (SLA, FCR, backlog, CSAT) e dos padrões a esconder nos dados.
2. **Geração dos dados:** script reproduzível com sazonalidade, incidente, crise de capacidade e gargalos.
3. **Exploração e métricas:** camada de métricas em pandas, separada da interface e coberta por testes.
4. **Dashboard:** app Streamlit com filtros, tradução para três idiomas e insights gerados a partir dos dados.
5. **Validação humana:** conferência dos números, das definições de KPI e da coerência das recomendações.

O arquivo [`CLAUDE.md`](CLAUDE.md) documenta as convenções do projeto para o Claude Code.

## 📁 Estrutura

```
it-service-desk-analytics/
├── app.py                  # Dashboard Streamlit
├── data/
│   ├── generate_data.py    # Gerador de dados sintéticos (seed fixa)
│   └── tickets.csv         # 11.149 chamados gerados
├── src/
│   ├── metrics.py          # KPIs e agregações (pandas puro)
│   └── i18n.py             # Traduções PT / EN / JA
├── tests/
│   └── test_metrics.py     # Testes de métricas, dados e traduções
├── .streamlit/config.toml  # Tema
├── CLAUDE.md               # Contexto do projeto para o Claude Code
└── requirements.txt
```

## ▶️ Como rodar

**Windows (atalho):** dê dois cliques em `rodar_dashboard.bat`. Ele cria o ambiente, instala as dependências e abre o dashboard. Para publicar alterações no GitHub, use `publicar_github.bat`.

**Manual:**

```bash
git clone https://github.com/PedroPato96/it-service-desk-analytics.git
cd it-service-desk-analytics
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py          # abre o dashboard em http://localhost:8501
pytest                        # roda os testes
python data/generate_data.py  # (opcional) regenera os dados
```

## 📖 Dicionário de dados

| Coluna | Descrição |
|---|---|
| `ticket_id` | Identificador do chamado (INC100000…) |
| `opened_at` / `first_response_at` / `resolved_at` | Abertura, primeira resposta e resolução |
| `status` | Closed, Resolved, In Progress, On Hold, New |
| `priority` | P1 (crítica) a P4 (baixa) |
| `category` / `subcategory` | Tipo do problema (8 categorias, 38 subcategorias) |
| `channel` | Portal, Email, Phone, Chat, Monitoring |
| `requester_department` / `site` | Departamento e unidade do solicitante |
| `support_level` / `assigned_team` / `assigned_agent` | Nível (N1–N3), equipe e analista |
| `escalated` / `reassignment_count` / `reopened` | Escalonamento, nº de reatribuições, reabertura |
| `sla_*_target_h` / `sla_*_breached` | Metas de SLA (h) e indicação de violação |
| `csat_score` | Nota de satisfação de 1 a 5 (vazio = não respondeu) |

**Metas de SLA:** P1 4 h · P2 8 h · P3 24 h · P4 72 h (resolução); P1 15 min · P2 1 h · P3 4 h · P4 8 h (1ª resposta).

## ⚠️ Sobre os dados

Os dados são **sintéticos**: empresa, pessoas e chamados são fictícios. Eles foram gerados para reproduzir padrões comuns em service desks reais, o que permite mostrar a análise completa sem expor dados de nenhuma empresa.

## 🚀 Próximos passos

- Previsão de volume semanal (séries temporais) para dimensionar a escala
- Classificação automática de chamados com LLM a partir do texto da descrição
- Deploy no Streamlit Community Cloud

## 👤 Autor

**Pedro Ricardo** · Certificado *Análise de Dados com IA*, Asimov Academy (2026)

[GitHub](https://github.com/PedroPato96)

Licença [MIT](LICENSE).
